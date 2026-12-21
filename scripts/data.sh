#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
py=.venv/bin/python
"$py" -m scripts.download_data "$@"
"$py" -m scripts.prepare_data --pilot
"$py" -m scripts.validate_data --pilot
"$py" -m scripts.prepare_data
"$py" -m scripts.validate_data
"$py" -m unittest discover -s tests -p test_dataset.py -v
