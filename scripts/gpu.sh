#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
mkdir -p results/runs
exec /usr/bin/caffeinate -i .venv/bin/python -u -m experiments.gpu "$@"
