#!/bin/bash
# Rebuild the whole forecast from scratch: data -> backtest -> 2027 predictions -> dashboard files
set -e
cd "$(dirname "$0")/src"
PY=../.venv/bin/python
$PY fetch.py
$PY rounds.py
$PY backtest.py
$PY predict.py
$PY export_dash.py
