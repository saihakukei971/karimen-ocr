#!/bin/bash
# 型の検査（pyright、standard）。開発用の道具一式（devtools）の pyright で、本番の部品一式の python を使って調べる
HERE=$(cd "$(dirname "$0")/.." && pwd)
# 部品の python の場所は test_config.json から grep で読む（testcfg.py は loguru で値を出すので、システムの python3 では動かない。2026-10-10）
PY=$(grep -oP '"部品のpython"\s*:\s*"\K[^"]+' "$HERE/karimen/tests/test_config.json")
exec "$(dirname "$PY")/../../../devtools/venv/bin/pyright" --pythonpath "$PY" -p "$HERE/pyproject.toml" "$@"
