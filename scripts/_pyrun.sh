#!/usr/bin/env bash
# Cross-platform Python launcher for AI log hooks.
# Tries .venv first, then python3 → python → py -3 on PATH; on Windows,
# falls back to common Python install locations because Git Bash launched by
# some hooks gets a stripped PATH that omits the Windows Python directory.
# Designed to be sourced or called as: bash scripts/_pyrun.sh <script> [args...]
#
# Exits 0 silently if no Python is found — hooks must never block the AI tool.
set -u

# Determine repo root (the directory containing this script's parent)
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

# 1. Ưu tiên Python trong .venv của project (Windows & Unix)
PY=""
for venv_cand in \
  "$REPO_ROOT/.venv/Scripts/python.exe" \
  "$REPO_ROOT/.venv/bin/python3" \
  "$REPO_ROOT/.venv/bin/python"; do
  if [ -x "$venv_cand" ]; then PY="$venv_cand"; break; fi
done

# 2. Fallback: tìm trên PATH
if [ -z "$PY" ]; then
  if command -v python3 >/dev/null 2>&1; then
    PY=python3
  elif command -v python >/dev/null 2>&1; then
    PY=python
  elif command -v py >/dev/null 2>&1; then
    PY="py -3"
  else
    # PATH lookup failed — probe standard Windows install locations.
    # Dùng $HOME thay vì glob * để tránh lỗi khi tên user có dấu cách.
    shopt -s nullglob 2>/dev/null || true
    for cand in \
      "$HOME/AppData/Local/Programs/Python/Python"*/python.exe \
      "/c/Program Files/Python"*/python.exe \
      "/c/Program Files (x86)/Python"*/python.exe \
      /c/Python*/python.exe; do
      if [ -x "$cand" ]; then PY="$cand"; break; fi
    done
    shopt -u nullglob 2>/dev/null || true
    [ -n "$PY" ] || exit 0
  fi
fi

# shellcheck disable=SC2086
exec "$PY" "$@"

