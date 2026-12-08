#!/bin/bash
# Keyboard report for adding per-key colours: ./keyboard-report.sh [--identify]
cd "$(dirname "$0")"
PY=python3
[ -x venv/bin/python3 ] && PY=venv/bin/python3
exec "$PY" -m legion_control.keyboard_report "$@"
