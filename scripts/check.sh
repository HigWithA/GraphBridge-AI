#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
npm --prefix frontend test
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python run.py --check
