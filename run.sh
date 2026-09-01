#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"
export UV_CACHE_DIR="${TMPDIR:-/tmp}/ls-demo-uv-cache"
uv sync
uv run streamlit run app.py
