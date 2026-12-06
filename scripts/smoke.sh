#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
LOG_DIR="${REPO_ROOT}/logs"
mkdir -p "${LOG_DIR}"

resolve_python() {
  local cand
  for cand in \
    "${REPO_ROOT}/.venv/bin/python" \
    "${REPO_ROOT}/.venv/Scripts/python.exe" \
    "$(command -v python 2>/dev/null || true)" \
    "$(command -v python3 2>/dev/null || true)"; do
    if [[ -n "${cand}" ]] && "${cand}" --version >/dev/null 2>&1; then
      echo "${cand}"
      return 0
    fi
  done
  echo "python"
}

PYTHON_BIN="$(resolve_python)"
SAMPLE_DIR="${REPO_ROOT}/data/sample"

has_sample_files=0
if [[ -d "${SAMPLE_DIR}" ]]; then
  while IFS= read -r -d '' _file; do
    has_sample_files=1
    break
  done < <(find "${SAMPLE_DIR}" -maxdepth 1 -type f ! -name '.*' -print0 2>/dev/null)
fi

e2e_status="UNKNOWN"
e2e_rc=0
eval_rc=0

echo "Running E2E smoke test..."
set +e
(
  cd "${REPO_ROOT}/backend"
  "${PYTHON_BIN}" -m pytest tests/e2e/test_smoke.py -rs -v
) >"${LOG_DIR}/smoke_e2e.log" 2>&1
e2e_rc=$?
set -e

if [[ "${e2e_rc}" -eq 0 ]]; then
  if grep -q "SKIPPED" "${LOG_DIR}/smoke_e2e.log"; then
    e2e_status="SKIPPED (data/sample/ absent)"
  else
    e2e_status="PASSED"
  fi
else
  e2e_status="FAILED (exit ${e2e_rc})"
fi

if [[ "${has_sample_files}" -eq 1 ]]; then
  echo "Generating seeded evaluation pack..."
  "${PYTHON_BIN}" "${REPO_ROOT}/eval/seeded/make_seeded.py" >"${LOG_DIR}/smoke_seeded.log" 2>&1
fi

echo "Running evaluation harness..."
set +e
"${PYTHON_BIN}" "${REPO_ROOT}/eval/run_eval.py" >"${LOG_DIR}/smoke_eval.log" 2>&1
eval_rc=$?
set -e

# Print one-screen summary
"${PYTHON_BIN}" - "${REPO_ROOT}/eval/report.json" "${e2e_status}" "${eval_rc}" <<'PY'
import json
import sys
from pathlib import Path

report_path = Path(sys.argv[1])
e2e_status = sys.argv[2]
eval_rc = int(sys.argv[3])

print("=" * 68)
print("DPR REVIEW ASSISTANT - SMOKE & EVAL SUMMARY")
print("=" * 68)
print(f"E2E Smoke Test : {e2e_status}")

if report_path.exists():
    data = json.loads(report_path.read_text(encoding="utf-8"))
    m = data.get("metrics") or {}
    rec = m.get("recall_overall")
    prec = m.get("precision")
    rec_str = f"{rec * 100:.1f}%" if rec is not None else "N/A"
    prec_str = f"{prec * 100:.1f}%" if prec is not None else "N/A"
    print(f"Eval Status    : {data.get('status')} (rc={eval_rc})")
    print(f"Seeded Errors  : {m.get('total_seeded', 0)} | Matched: {m.get('matched_total', 0)} "
          f"(exact={m.get('matched_exact', 0)}, fallback={m.get('matched_fallback', 0)})")
    print(f"Recall / Prec  : Recall={rec_str} | Precision={prec_str}")
    print(f"Misses / FPs   : Misses={m.get('misses_count', 0)} | False Positives={m.get('false_positives_count', 0)}")
    by_sev = m.get("recall_by_severity") or {}
    sev_parts = []
    for sev in ("critical", "major", "minor", "advisory"):
        s = by_sev.get(sev) or {}
        r = s.get("recall")
        r_txt = f"{r * 100:.0f}%" if r is not None else "N/A"
        sev_parts.append(f"{sev}={s.get('matched_total', 0)}/{s.get('seeded', 0)} ({r_txt})")
    print("By Severity    : " + ", ".join(sev_parts))
    if data.get("status_reason"):
        print(f"Details        : {data['status_reason']}")
else:
    print(f"Eval Report    : missing ({report_path})")

print("-" * 68)
print("Logs: logs/smoke_e2e.log, logs/smoke_eval.log | Report: eval/report.md")
print("=" * 68)
PY

if [[ "${e2e_rc}" -ne 0 ]]; then
  exit "${e2e_rc}"
fi
if [[ "${has_sample_files}" -eq 1 && "${eval_rc}" -ne 0 ]]; then
  exit "${eval_rc}"
fi
exit 0
