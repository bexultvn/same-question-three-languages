# Same Question, Three Languages

**Reproducibility materials for:** *Same Question, Three Languages: Evaluating Large Language Models on Parallel Kazakh, Russian, and English Exam Questions*.

> Reproducibility archive for a manuscript submitted to the Journal of Problems in
> Computer Science and Information Technologies (Al-Farabi Kazakh National University),
> November 2026. The answer key is the one recorded in `data/UNT_dataset_v1.jsonl`
> (K067 = A; see [docs/K067_DECISION.md](docs/K067_DECISION.md)).

## What is here

- `data/UNT_dataset_v1.jsonl`: 600 translated question records (200 items × 3 languages), with the answer key.
- `data/raw_responses.jsonl`: 6,048 saved API calls (3 Nov 2026), with full prompts and responses.
- `code/run.py`: original OpenRouter request script, with recorded model IDs and settings.
- `code/analyze.py`: majority-vote scoring and all statistical analyses reported in the paper.
- `code/check_integrity.py`: file-integrity and linkage checks.
- `code/reproduce.sh`: runs the integrity check and the full analysis.
- `results/archive_superseded/`: files from a superseded intermediate analysis (K067 = D), kept only as a record. See the README in that folder.
- `docs/K067_DECISION.md`: decision record for the K067 answer key.
- `docs/SOURCE_REGISTER.csv`: source attribution register for the questions.
- `DATA_RIGHTS.md`: provenance and redistribution notice for the question content.
- `SHA256SUMS.txt`: SHA-256 checksums of all files.

## Reproduce the results

Python 3.11+ recommended (package versions are pinned in `requirements.txt`).

```bash
python -m venv .venv
source .venv/bin/activate             # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python code/check_integrity.py
python code/analyze.py data/raw_responses.jsonl data/UNT_dataset_v1.jsonl out/
```

Or run `bash code/reproduce.sh`, which does the last two steps.

The analysis does **not** call an LLM API and needs no API key or credits. It writes
`scored_calls.csv`, `scored_items.csv` and `tables.pkl` (all result tables as pandas
DataFrames) to `out/`. Bootstrap confidence intervals use a fixed random seed (2026).

The results reported in the paper are computed by this script, scored with the answer
key recorded in the dataset. This includes the language-fidelity figure, which is the automatic score
produced by `code/analyze.py` (explanation language detected per call).

An optional item-exclusion sensitivity analysis can be run by passing comma-separated
item IDs as a fourth argument, e.g.
`python code/analyze.py data/raw_responses.jsonl data/UNT_dataset_v1.jsonl out_excl/ K067`.

`run.py` is included for methodological transparency. Re-running the experiment would
make new paid API calls and is not needed to reproduce the saved results.

## How the experiment was performed

Five models were given matching multiple-choice questions in Kazakh, Russian and
English, using zero temperature and an answer-first prompt. Two calls were made
per model/question/language; a third was requested where the first two disagreed.
A total of 6,048 calls are saved, with 48 third runs. Original model identifiers,
per-call settings and timestamps are in the JSONL data.

## Data rights

The questions come from publicly accessible educational websites and practice
collections. They were translated or adapted for this study and are shared here for
research verification only. See [DATA_RIGHTS.md](DATA_RIGHTS.md) and
[docs/SOURCE_REGISTER.csv](docs/SOURCE_REGISTER.csv). The MIT license in `LICENSE_CODE`
covers only the study authors' code. It does not license the question texts,
translations or raw model outputs.

## How to cite

Nessipbekov B., Baineyev Z. "Same Question, Three Languages: Evaluating Large Language
Models on Parallel Kazakh, Russian and English Exam Questions." Manuscript under review, 2026.
