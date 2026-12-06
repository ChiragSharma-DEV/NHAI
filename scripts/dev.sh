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
export VITE_USE_MOCKS="${VITE_USE_MOCKS:-false}"

BACKEND_PID=""
FRONTEND_PID=""

cleanup() {
  local exit_code=$?
  if [[ -n "${FRONTEND_PID}" ]] && kill -0 "${FRONTEND_PID}" >/dev/null 2>&1; then
    kill "${FRONTEND_PID}" >/dev/null 2>&1 || true
  fi
  if [[ -n "${BACKEND_PID}" ]] && kill -0 "${BACKEND_PID}" >/dev/null 2>&1; then
    kill "${BACKEND_PID}" >/dev/null 2>&1 || true
  fi
  exit "${exit_code}"
}
trap cleanup INT TERM EXIT

echo "Starting DPR Review Assistant..."
echo "  Backend log : ${LOG_DIR}/backend.log"
echo "  Frontend log: ${LOG_DIR}/frontend.log"

(
  cd "${REPO_ROOT}/backend"
  exec "${PYTHON_BIN}" -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
) >"${LOG_DIR}/backend.log" 2>&1 &
BACKEND_PID=$!

(
  cd "${REPO_ROOT}/frontend"
  exec npm run dev -- --host 0.0.0.0 --port 5173
) >"${LOG_DIR}/frontend.log" 2>&1 &
FRONTEND_PID=$!

echo "  Backend API : http://localhost:8000 (PID ${BACKEND_PID})"
echo "  Frontend UI : http://localhost:5173 (PID ${FRONTEND_PID})"
echo "Press Ctrl+C to stop both servers."

wait "${BACKEND_PID}" "${FRONTEND_PID}"
