#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python code/check_integrity.py
mkdir -p results/recomputed_original_key_A
python code/analyze.py data/raw_responses.jsonl data/UNT_dataset_v1.jsonl results/recomputed_original_key_A
printf '\nNOTE: This reproduces original JSONL with K067=A, not the draft paper's D-key figures.\n'
