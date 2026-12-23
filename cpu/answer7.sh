#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
PYTHONPATH=.:.local .venv/bin/python .local/answer7.py >>.local/answer7.log 2>>.local/answer7.err
