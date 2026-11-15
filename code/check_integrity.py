#!/usr/bin/env python3
"""Integrity checks for the archived, unmodified November 2026 experiment."""
import json, pathlib, collections, sys
root = pathlib.Path(__file__).resolve().parent.parent
def read(name):
    with (root / name).open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]
data = read("data/UNT_dataset_v1.jsonl")
raw = read("data/raw_responses.jsonl")
assert len(data)==600, f"Expected 600 translated items; got {len(data)}"
assert len(raw)==6048, f"Expected 6048 calls; got {len(raw)}"
ids = {(x["item_id"],x["lang"]) for x in data}
assert len(ids)==600
assert len({x["item_id"] for x in data})==200
assert len({(x["model"],x["item_id"],x["lang"],x["run"]) for x in raw})==len(raw)
assert all((r["item_id"],r["lang"]) in ids for r in raw)
assert not [r for r in raw if r.get("error")]
assert all(r.get('letter') in 'ABCD' for r in raw)
keymap={(x['item_id'],x['lang']):x['answer'] for x in data}
assert all(r['answer']==keymap[r['item_id'],r['lang']] for r in raw)
print('PASS: 200 items x 3 languages, 6048 unique model calls; keys match unmodified original dataset.')
print('WARNING: original K067 uses answer A; the original workbook and paper reflect D. See docs/K067_DECISION.md.')
