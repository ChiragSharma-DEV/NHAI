"""Evaluation harness for DPR Review Assistant.

Runs (or loads) a DPR review run on the seeded error pack, scores observations
against eval/seeded/ground_truth.json using exact rule_id matching first and
explicitly labelled (category, severity) fallback matching second, and writes
eval/report.md and eval/report.json.
"""

from __future__ import annotations

import argparse
import gc
import json
import os
import shutil
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

DEFAULT_SAMPLE_DIR = REPO_ROOT / "data" / "sample"
DEFAULT_SEEDED_DIR = REPO_ROOT / "data" / "seeded"
DEFAULT_GROUND_TRUTH = REPO_ROOT / "eval" / "seeded" / "ground_truth.json"
DEFAULT_REPORT_MD = REPO_ROOT / "eval" / "report.md"
DEFAULT_REPORT_JSON = REPO_ROOT / "eval" / "report.json"

DEFAULT_UNLABELLED_DRAWINGS = (
    "NH 753B - Plan & Profile.pdf",
    "Netrang Road Furniture Drawing.pdf",
)

SEVERITIES = ("critical", "major", "minor", "advisory")

_RULE_PREFIX_CATEGORY = {
    "P1": "cross_document",
    "P2": "arithmetic",
    "P3": "technical",
    "P4": "completeness",
    "P5": "code_reference",
}


def infer_category(rule_id: str, error_type: str = "") -> str:
    prefix = rule_id.split("-", 1)[0].upper() if rule_id else ""
    if prefix in _RULE_PREFIX_CATEGORY:
        return _RULE_PREFIX_CATEGORY[prefix]
    if error_type.startswith("boq_") or error_type == "unit_mismatch":
        return "arithmetic"
    if error_type == "superseded_code_citation":
        return "code_reference"
    return "cross_document"


def load_ground_truth(path: Path) -> list[dict[str, Any]]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(raw, list):
        return list(raw)
    if isinstance(raw, dict) and isinstance(raw.get("errors"), list):
        return list(raw["errors"])
    raise ValueError(f"Unexpected ground_truth format in {path}")


def partition_unlabelled_drawing_observations(
    observations: list[dict[str, Any]],
    evidence_meta: dict[str, tuple[str, int]],
    unlabelled_drawings: tuple[str, ...] | set[str] = DEFAULT_UNLABELLED_DRAWINGS,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Separate observations originating on unlabelled drawings so they do not inflate seeded FPs."""
    unlabelled_low = {name.strip().lower() for name in unlabelled_drawings}
    scored_obs: list[dict[str, Any]] = []
    drawing_obs: list[dict[str, Any]] = []

    for obs in observations:
        eids = obs.get("evidence_ids") or []
        ev_docs = [evidence_meta[eid][0].strip().lower() for eid in eids if eid in evidence_meta]
        if ev_docs and any(d in unlabelled_low for d in ev_docs):
            drawing_obs.append(obs)
        else:
            scored_obs.append(obs)
    return scored_obs, drawing_obs


def verify_b1_observations(observations: list[dict[str, Any]]) -> dict[str, Any]:
    """Check whether any B-1 observations appear on the full run."""
    hits = [
        {
            "observation_id": obs.get("id"),
            "rule_id": obs.get("rule_id"),
            "severity": obs.get("severity"),
            "title": obs.get("title"),
            "evidence_ids": obs.get("evidence_ids") or [],
        }
        for obs in observations
        if "b-1" in f"{obs.get('title', '')} {obs.get('summary', '')} {(obs.get('context') or {}).get('structure_id', '')}".lower()
    ]
    return {"present": bool(hits), "count": len(hits), "observations": hits}


def _candidate_context_score(
    err: dict[str, Any],
    obs: dict[str, Any],
    evidence_meta: dict[str, tuple[str, int]],
) -> int:
    score = 0
    target_ref = str(err.get("target_ref") or "").strip().lower()
    ctx = obs.get("context") or {}
    sid = str(ctx.get("structure_id") or "").strip().lower()
    blob = f"{obs.get('title', '')} {obs.get('summary', '')} {sid}".lower()
    if target_ref and (target_ref == sid or target_ref in blob):
        score += 4

    err_doc = str(err.get("document") or "").strip().lower()
    err_page = err.get("page")
    for eid in obs.get("evidence_ids") or []:
        meta = evidence_meta.get(eid)
        if meta is None:
            continue
        ev_doc, ev_page = meta
        if err_doc and ev_doc.lower() == err_doc:
            score += 2
            if err_page is not None and ev_page == err_page:
                score += 1
            break
    return score


def evaluate_observations(
    seeded_errors: list[dict[str, Any]],
    observations: list[dict[str, Any]],
    evidence_meta: dict[str, tuple[str, int]] | None = None,
) -> dict[str, Any]:
    """Match seeded errors 1-to-1 against observations and compute recall & precision."""
    ev_meta = evidence_meta or {}
    used_obs_indices: set[int] = set()
    matched_by_err_idx: dict[int, dict[str, Any]] = {}

    # Pass 1: exact rule_id match
    for err_idx, err in enumerate(seeded_errors):
        expected_rule = str(err["expected_rule_id"])
        candidates: list[tuple[int, int]] = []
        for obs_idx, obs in enumerate(observations):
            if obs_idx in used_obs_indices:
                continue
            if str(obs.get("rule_id") or "") == expected_rule:
                score = _candidate_context_score(err, obs, ev_meta)
                candidates.append((score, -obs_idx))
        if candidates:
            candidates.sort(reverse=True)
            chosen_idx = -candidates[0][1]
            used_obs_indices.add(chosen_idx)
            obs = observations[chosen_idx]
            matched_by_err_idx[err_idx] = {
                "error_id": err["error_id"],
                "type": err["type"],
                "document": err["document"],
                "page": err["page"],
                "expected_rule_id": expected_rule,
                "expected_severity": err["expected_severity"],
                "match_type": "exact_rule_id",
                "matched_observation_id": obs.get("id"),
                "matched_rule_id": obs.get("rule_id"),
                "matched_category": obs.get("category"),
                "matched_severity": obs.get("severity"),
                "matched_title": obs.get("title"),
            }

    # Pass 2: fallback (category + severity) match, explicitly labelled
    for err_idx, err in enumerate(seeded_errors):
        if err_idx in matched_by_err_idx:
            continue
        expected_cat = str(
            err.get("expected_category")
            or infer_category(str(err["expected_rule_id"]), str(err.get("type") or ""))
        )
        expected_sev = str(err["expected_severity"])
        candidates = []
        for obs_idx, obs in enumerate(observations):
            if obs_idx in used_obs_indices:
                continue
            if str(obs.get("category") or "") == expected_cat and str(obs.get("severity") or "") == expected_sev:
                score = _candidate_context_score(err, obs, ev_meta)
                candidates.append((score, -obs_idx))
        if candidates:
            candidates.sort(reverse=True)
            chosen_idx = -candidates[0][1]
            used_obs_indices.add(chosen_idx)
            obs = observations[chosen_idx]
            matched_by_err_idx[err_idx] = {
                "error_id": err["error_id"],
                "type": err["type"],
                "document": err["document"],
                "page": err["page"],
                "expected_rule_id": err["expected_rule_id"],
                "expected_severity": expected_sev,
                "match_type": "fallback_category_severity",
                "matched_observation_id": obs.get("id"),
                "matched_rule_id": obs.get("rule_id"),
                "matched_category": obs.get("category"),
                "matched_severity": obs.get("severity"),
                "matched_title": obs.get("title"),
            }

    matches = [matched_by_err_idx[i] for i in sorted(matched_by_err_idx.keys())]
    misses = [
        {
            "error_id": err["error_id"],
            "type": err["type"],
            "document": err["document"],
            "page": err["page"],
            "expected_rule_id": err["expected_rule_id"],
            "expected_category": err.get("expected_category")
            or infer_category(str(err["expected_rule_id"]), str(err.get("type") or "")),
            "expected_severity": err["expected_severity"],
            "description": err["description"],
        }
        for i, err in enumerate(seeded_errors)
        if i not in matched_by_err_idx
    ]
    false_positives = [
        {
            "observation_id": obs.get("id"),
            "rule_id": obs.get("rule_id"),
            "category": obs.get("category"),
            "severity": obs.get("severity"),
            "title": obs.get("title"),
            "summary": obs.get("summary"),
            "evidence_ids": obs.get("evidence_ids") or [],
        }
        for idx, obs in enumerate(observations)
        if idx not in used_obs_indices
    ]

    total_seeded = len(seeded_errors)
    total_obs = len(observations)
    matched_exact = sum(1 for m in matches if m["match_type"] == "exact_rule_id")
    matched_fallback = sum(1 for m in matches if m["match_type"] == "fallback_category_severity")
    matched_total = len(matches)

    recall_overall = round(matched_total / total_seeded, 4) if total_seeded > 0 else None
    recall_exact_only = round(matched_exact / total_seeded, 4) if total_seeded > 0 else None
    precision = round(matched_total / total_obs, 4) if total_obs > 0 else (0.0 if total_seeded > 0 else None)
    precision_exact_only = round(matched_exact / total_obs, 4) if total_obs > 0 else (0.0 if total_seeded > 0 else None)

    by_sev: dict[str, dict[str, Any]] = {}
    for sev in SEVERITIES:
        sev_errs = [i for i, e in enumerate(seeded_errors) if str(e["expected_severity"]) == sev]
        sev_exact = sum(
            1 for i in sev_errs if i in matched_by_err_idx and matched_by_err_idx[i]["match_type"] == "exact_rule_id"
        )
        sev_fb = sum(
            1
            for i in sev_errs
            if i in matched_by_err_idx and matched_by_err_idx[i]["match_type"] == "fallback_category_severity"
        )
        sev_tot = sev_exact + sev_fb
        sev_n = len(sev_errs)
        by_sev[sev] = {
            "seeded": sev_n,
            "matched_exact": sev_exact,
            "matched_fallback": sev_fb,
            "matched_total": sev_tot,
            "missed": sev_n - sev_tot,
            "recall": round(sev_tot / sev_n, 4) if sev_n > 0 else None,
        }

    return {
        "total_seeded": total_seeded,
        "total_observations": total_obs,
        "matched_exact": matched_exact,
        "matched_fallback": matched_fallback,
        "matched_total": matched_total,
        "misses_count": len(misses),
        "false_positives_count": len(false_positives),
        "recall_overall": recall_overall,
        "recall_exact_only": recall_exact_only,
        "precision": precision,
        "precision_exact_only": precision_exact_only,
        "recall_by_severity": by_sev,
        "matches": matches,
        "misses": misses,
        "false_positives": false_positives,
    }


def _fmt_pct(val: float | None) -> str:
    if val is None:
        return "N/A"
    return f"{val * 100:.1f}%"


def render_report_markdown(report: dict[str, Any]) -> str:
    lines: list[str] = [
        "# DPR Review Assistant - Seeded Evaluation Report",
        "",
        f"- **Generated at:** {report['generated_at']}",
        f"- **Status:** `{report['status']}`",
    ]
    if report.get("status_reason"):
        lines.append(f"- **Details:** {report['status_reason']}")
    if report.get("run_id"):
        lines.append(f"- **Run ID:** `{report['run_id']}` (`{report.get('run_status')}`)")
    if report.get("warnings"):
        lines.append(f"- **Pipeline Warnings ({len(report['warnings'])}):** " + "; ".join(report["warnings"]))
    if report.get("excluded_files"):
        lines.append("- **Excluded Files (pre-upload guard):**")
        for item in report["excluded_files"]:
            lines.append(f"  - `{item['filename']}`: {item['reason']}")
    lines.append("")

    metrics = report.get("metrics") or {}
    lines.extend(
        [
            "## Summary Metrics",
            "",
            "| Metric | Value | Notes |",
            "|---|---:|---|",
            f"| Seeded errors | {metrics.get('total_seeded', 0)} | Ground-truth labelled defects |",
            f"| Observations emitted | {metrics.get('total_observations', 0)} | Total observations returned by run |",
            f"| Matched (exact `rule_id`) | {metrics.get('matched_exact', 0)} | Strict rule-level match |",
            f"| Matched (fallback `category` + `severity`) | {metrics.get('matched_fallback', 0)} | Explicitly labelled fallback |",
            f"| Misses | {metrics.get('misses_count', 0)} | Seeded errors with no matching observation |",
            f"| False positives (for review) | {metrics.get('false_positives_count', 0)} | Observations matching no seeded error |",
            f"| **Overall Recall** | **{_fmt_pct(metrics.get('recall_overall'))}** | Exact-only: {_fmt_pct(metrics.get('recall_exact_only'))} |",
            f"| **Precision** | **{_fmt_pct(metrics.get('precision'))}** | Exact-only: {_fmt_pct(metrics.get('precision_exact_only'))} |",
            "",
            "## Recall by Severity",
            "",
            "| Severity | Seeded | Matched (Exact) | Matched (Fallback) | Missed | Recall |",
            "|---|---:|---:|---:|---:|---:|",
        ]
    )

    by_sev = metrics.get("recall_by_severity") or {}
    for sev in SEVERITIES:
        row = by_sev.get(sev, {})
        lines.append(
            f"| `{sev}` | {row.get('seeded', 0)} | {row.get('matched_exact', 0)} | "
            f"{row.get('matched_fallback', 0)} | {row.get('missed', 0)} | {_fmt_pct(row.get('recall'))} |"
        )

    lines.extend(["", "## Matched Seeded Errors", ""])
    matches = metrics.get("matches") or []
    if matches:
        lines.extend(
            [
                "| Error ID | Type | Expected Rule | Match Type | Observation ID | Observed Rule | Severity |",
                "|---|---|---|---|---|---|---|",
            ]
        )
        for m in matches:
            lines.append(
                f"| `{m['error_id']}` | `{m['type']}` | `{m['expected_rule_id']}` | "
                f"`{m['match_type']}` | `{m['matched_observation_id']}` | `{m['matched_rule_id']}` | "
                f"`{m['matched_severity']}` |"
            )
    else:
        lines.append("_No seeded errors matched._")

    lines.extend(["", "## Misses", ""])
    misses = metrics.get("misses") or []
    if misses:
        lines.extend(
            [
                "| Error ID | Type | Document | Page | Expected Rule | Expected Severity | Description |",
                "|---|---|---|---:|---|---|---|",
            ]
        )
        for miss in misses:
            desc = str(miss.get("description", "")).replace("|", "\\|")
            lines.append(
                f"| `{miss['error_id']}` | `{miss['type']}` | `{miss['document']}` | "
                f"{miss['page']} | `{miss['expected_rule_id']}` | `{miss['expected_severity']}` | {desc} |"
            )
    else:
        if metrics.get("total_seeded", 0) > 0:
            lines.append("_Zero misses: all seeded errors matched._")
        else:
            lines.append("_Evaluation did not execute against a populated sample pack._")

    lines.extend(["", "## False Positives (Observations Matching No Seeded Error)", ""])
    fps = metrics.get("false_positives") or []
    if fps:
        lines.extend(
            [
                "| Observation ID | Rule ID | Category | Severity | Title | Review Note |",
                "|---|---|---|---|---|---|",
            ]
        )
        for fp in fps:
            title = str(fp.get("title") or "").replace("|", "\\|")
            summary = str(fp.get("summary") or "").replace("|", "\\|")
            if len(summary) > 120:
                summary = summary[:117] + "..."
            lines.append(
                f"| `{fp.get('observation_id')}` | `{fp.get('rule_id')}` | `{fp.get('category')}` | "
                f"`{fp.get('severity')}` | {title} | {summary} |"
            )
    else:
        lines.append("_No unmatched observations._")

    unlabelled = report.get("unlabelled_drawing_findings") or {}
    u_obs = unlabelled.get("observations") or []
    lines.extend(["", "## Unlabelled Drawing Findings (Excluded from Seeded Metric)", ""])
    if u_obs:
        lines.append(
            f"_Count: {len(u_obs)} observation(s) originating on unlabelled drawings "
            f"({', '.join(unlabelled.get('documents') or [])})._"
        )
        lines.extend(
            [
                "",
                "| Observation ID | Rule ID | Category | Severity | Title |",
                "|---|---|---|---|---|",
            ]
        )
        for item in u_obs[:50]:
            title = str(item.get("title") or "").replace("|", "\\|")
            lines.append(
                f"| `{item.get('observation_id')}` | `{item.get('rule_id')}` | "
                f"`{item.get('category')}` | `{item.get('severity')}` | {title} |"
            )
    else:
        lines.append("_No unlabelled drawing observations reported._")

    b1 = report.get("b1_verification")
    if b1 is not None:
        lines.extend(["", "## B-1 Verification on Full Run", ""])
        lines.append(f"- **Present:** `{b1.get('present')}` (`count={b1.get('count', 0)}`)")
        for hit in b1.get("observations") or []:
            lines.append(f"  - `{hit.get('observation_id')}` (`{hit.get('rule_id')}`, `{hit.get('severity')}`): {hit.get('title')}")

    oos = report.get("out_of_scope_units") or []
    if oos:
        lines.extend(["", "## Out-of-Scope Files / Units", ""])
        for u in oos:
            lines.append(f"- `{u.get('ref')}` (`{u.get('unchecked_reason')}`)")

    lines.append("")
    return "\n".join(lines)


def _filter_uploadable_files(
    seeded_dir: Path,
    max_xlsx_rows: int = 0,
) -> tuple[list[Path], list[dict[str, str]]]:
    import openpyxl

    from app.core.config import ALLOWED_EXTENSIONS, MAX_UPLOAD_BYTES

    candidates = sorted(
        [p for p in seeded_dir.iterdir() if p.is_file() and not p.name.startswith(".")],
        key=lambda p: p.name,
    )
    uploadable: list[Path] = []
    excluded: list[dict[str, str]] = []

    for p in candidates:
        ext = p.suffix.lower()
        if ext not in ALLOWED_EXTENSIONS:
            excluded.append({"filename": p.name, "reason": f"Unsupported extension '{ext}'"})
            continue
        size = p.stat().st_size
        if size > MAX_UPLOAD_BYTES:
            excluded.append({"filename": p.name, "reason": f"Exceeds MAX_UPLOAD_BYTES ({size} > {MAX_UPLOAD_BYTES})"})
            continue
        if ext in {".xlsx", ".xlsm"} and max_xlsx_rows > 0:
            too_big_sheet: tuple[str, int] | None = None
            wb = openpyxl.load_workbook(p, read_only=True, data_only=True)
            try:
                for sname in wb.sheetnames:
                    mr = wb[sname].max_row or 0
                    if mr > max_xlsx_rows:
                        too_big_sheet = (sname, mr)
                        break
            finally:
                wb.close()
            if too_big_sheet is not None:
                excluded.append(
                    {
                        "filename": p.name,
                        "reason": (
                            f"Sheet '{too_big_sheet[0]}' reports max_row={too_big_sheet[1]} > {max_xlsx_rows} "
                            "(causes EXT xlsx_extract.py hang)"
                        ),
                    }
                )
                continue
        uploadable.append(p)

    return uploadable, excluded


def _cleanup_temp_dir(tmp_dir: Path, retries: int = 5, delay_s: float = 0.25) -> None:
    """Remove temporary eval storage directory, retrying on transient Windows file locks."""
    for attempt in range(retries):
        try:
            if tmp_dir.exists():
                shutil.rmtree(tmp_dir)
            return
        except OSError as exc:
            if attempt + 1 < retries:
                gc.collect()
                time.sleep(delay_s)
            else:
                print(
                    f"Warning: could not cleanly remove {tmp_dir} after {retries} attempts: {exc}",
                    file=sys.stderr,
                )
                shutil.rmtree(tmp_dir, ignore_errors=True)


def _run_pipeline_on_seeded_pack(
    seeded_dir: Path,
    poll_timeout_s: float = 900.0,
    max_xlsx_rows: int = 0,
) -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, tuple[str, int]], list[dict[str, str]], dict[str, Any]]:
    from fastapi.testclient import TestClient

    from app.main import app
    from app.models.db import init_db, reset_engine

    files, excluded = _filter_uploadable_files(seeded_dir, max_xlsx_rows=max_xlsx_rows)
    if not files:
        raise FileNotFoundError(f"No uploadable files found in seeded directory: {seeded_dir}")

    tmp_dir = Path(tempfile.mkdtemp(prefix="dpr_eval_"))
    prev_storage = os.environ.get("DPR_STORAGE")
    os.environ["DPR_STORAGE"] = str(tmp_dir)
    try:
        reset_engine()
        init_db()
        with TestClient(app) as client:
            run_resp = client.post("/api/runs", json={"name": "QA Seeded Eval Run"})
            run_resp.raise_for_status()
            run_data = run_resp.json()
            run_id = run_data["id"]

            upload_files = [("files", (p.name, p.read_bytes(), "application/octet-stream")) for p in files]
            up_resp = client.post(f"/api/runs/{run_id}/documents", files=upload_files)
            up_resp.raise_for_status()
            docs = up_resp.json()
            doc_filename_by_id = {d["id"]: d["filename"] for d in docs}

            proc_resp = client.post(f"/api/runs/{run_id}/process")
            if proc_resp.status_code != 202:
                raise RuntimeError(f"POST /process failed ({proc_resp.status_code}): {proc_resp.text}")

            deadline = time.monotonic() + poll_timeout_s
            run_state = proc_resp.json()
            while run_state.get("status") == "processing" and time.monotonic() < deadline:
                time.sleep(0.1)
                r = client.get(f"/api/runs/{run_id}")
                r.raise_for_status()
                run_state = r.json()

            obs_resp = client.get(f"/api/runs/{run_id}/observations")
            obs_resp.raise_for_status()
            observations = obs_resp.json()

            ev_meta: dict[str, tuple[str, int]] = {}
            seen_eids: set[str] = set()
            for obs in observations:
                for eid in obs.get("evidence_ids") or []:
                    if eid in seen_eids:
                        continue
                    seen_eids.add(eid)
                    ev_resp = client.get(f"/api/evidence/{eid}")
                    if ev_resp.status_code == 200:
                        ev_json = ev_resp.json()
                        fname = doc_filename_by_id.get(ev_json["document_id"], ev_json["document_id"])
                        ev_meta[eid] = (fname, int(ev_json["page"]))

            cov_resp = client.get(f"/api/runs/{run_id}/coverage")
            coverage_json = cov_resp.json() if cov_resp.status_code == 200 else {}

            return run_state, observations, ev_meta, excluded, coverage_json, docs
    finally:
        # Stop the backend/SQLite engine before deleting temp storage on Windows.
        reset_engine()
        gc.collect()
        if prev_storage is None:
            os.environ.pop("DPR_STORAGE", None)
        else:
            os.environ["DPR_STORAGE"] = prev_storage
        _cleanup_temp_dir(tmp_dir)


def write_reports(report: dict[str, Any], out_md: Path, out_json: Path) -> None:
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    out_md.write_text(render_report_markdown(report), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate DPR Review observations against seeded ground truth.")
    parser.add_argument("--sample-dir", type=Path, default=DEFAULT_SAMPLE_DIR)
    parser.add_argument("--seeded-dir", type=Path, default=DEFAULT_SEEDED_DIR)
    parser.add_argument("--ground-truth", type=Path, default=DEFAULT_GROUND_TRUTH)
    parser.add_argument("--observations-json", type=Path, default=None, help="Offline observations JSON list for scoring.")
    parser.add_argument("--out-md", type=Path, default=DEFAULT_REPORT_MD)
    parser.add_argument("--out-json", type=Path, default=DEFAULT_REPORT_JSON)
    parser.add_argument("--timeout", type=float, default=900.0)
    parser.add_argument("--max-xlsx-rows", type=int, default=0)
    parser.add_argument(
        "--unlabelled-drawing",
        action="append",
        default=[],
        help="Filename of an unlabelled drawing whose findings are reported separately.",
    )
    args = parser.parse_args()

    now_str = datetime.now(timezone.utc).isoformat()

    # Offline scoring mode
    if args.observations_json is not None:
        seeded_errors = load_ground_truth(args.ground_truth)
        observations = json.loads(args.observations_json.read_text(encoding="utf-8"))
        metrics = evaluate_observations(seeded_errors, observations)
        report = {
            "generated_at": now_str,
            "status": "completed",
            "status_reason": "Evaluated offline observations JSON",
            "metrics": metrics,
        }
        write_reports(report, args.out_md, args.out_json)
        print(
            f"Eval complete: recall={_fmt_pct(metrics['recall_overall'])}, "
            f"precision={_fmt_pct(metrics['precision'])}, "
            f"misses={metrics['misses_count']}, fp={metrics['false_positives_count']}"
        )
        return 0

    # Ensure seeded pack exists if data/sample/ is present
    if not args.ground_truth.exists() or not args.seeded_dir.exists() or not any(args.seeded_dir.iterdir()):
        sample_files = (
            [p for p in args.sample_dir.rglob("*") if p.is_file() and not p.name.startswith(".")]
            if args.sample_dir.exists()
            else []
        )
        if not sample_files:
            empty_metrics = evaluate_observations([], [])
            report = {
                "generated_at": now_str,
                "status": "skipped_no_sample",
                "status_reason": (
                    f"Sample directory {args.sample_dir} is absent or empty; "
                    "cannot generate seeded pack or execute live pipeline evaluation."
                ),
                "metrics": empty_metrics,
            }
            write_reports(report, args.out_md, args.out_json)
            print(f"SKIPPED: {report['status_reason']}", file=sys.stderr)
            return 2

        from seeded.make_seeded import generate_seeded_pack  # type: ignore[import-not-found]

        generate_seeded_pack(
            sample_dir=args.sample_dir,
            output_dir=args.seeded_dir,
            ground_truth_path=args.ground_truth,
        )

    seeded_errors = load_ground_truth(args.ground_truth)
    run_state, observations, ev_meta, excluded_files, coverage_json, docs_list = _run_pipeline_on_seeded_pack(
        args.seeded_dir,
        poll_timeout_s=args.timeout,
        max_xlsx_rows=args.max_xlsx_rows,
    )
    unlabelled_names = tuple(args.unlabelled_drawing) if args.unlabelled_drawing else DEFAULT_UNLABELLED_DRAWINGS
    scored_obs, drawing_obs = partition_unlabelled_drawing_observations(
        observations,
        ev_meta,
        unlabelled_drawings=unlabelled_names,
    )
    metrics = evaluate_observations(seeded_errors, scored_obs, evidence_meta=ev_meta)
    b1_info = verify_b1_observations(observations)
    oos_units = [
        u for u in (coverage_json.get("unchecked") or []) if u.get("unchecked_reason") == "out_of_scope"
    ]

    run_status = run_state.get("status")
    status = "completed" if run_status == "ready" else "pipeline_failed"
    status_reason = run_state.get("error") or (
        "Pipeline completed successfully" if status == "completed" else f"Run ended with status={run_status}"
    )

    report = {
        "generated_at": now_str,
        "status": status,
        "status_reason": status_reason,
        "run_id": run_state.get("id"),
        "run_status": run_status,
        "document_count": len(docs_list),
        "documents": [
            {
                "id": d.get("id"),
                "filename": d.get("filename"),
                "kind": d.get("kind"),
                "status": d.get("status"),
                "page_count": d.get("page_count"),
            }
            for d in docs_list
        ],
        "total_observations_unpartitioned": len(observations),
        "warnings": run_state.get("warnings") or [],
        "excluded_files": excluded_files,
        "metrics": metrics,
        "unlabelled_drawing_findings": {
            "documents": list(unlabelled_names),
            "count": len(drawing_obs),
            "observations": [
                {
                    "observation_id": o.get("id"),
                    "rule_id": o.get("rule_id"),
                    "category": o.get("category"),
                    "severity": o.get("severity"),
                    "title": o.get("title"),
                }
                for o in drawing_obs
            ],
        },
        "b1_verification": b1_info,
        "out_of_scope_units": oos_units,
    }
    write_reports(report, args.out_md, args.out_json)

    print(
        f"Eval status={status} | seeded={metrics['total_seeded']} | obs={metrics['total_observations']} | "
        f"recall={_fmt_pct(metrics['recall_overall'])} | precision={_fmt_pct(metrics['precision'])} | "
        f"misses={metrics['misses_count']} | fp={metrics['false_positives_count']}"
    )
    return 0 if status == "completed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
