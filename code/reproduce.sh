#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python code/check_integrity.py
python code/analyze.py data/raw_responses.jsonl data/UNT_dataset_v1.jsonl out/
printf '\nDone. Results are in out/ (scored with the dataset answer key, K067 = A).\n'
