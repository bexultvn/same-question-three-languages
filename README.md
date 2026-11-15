# Same Question, Three Languages

**Reproducibility materials for:** *Same Question, Three Languages: Evaluating Large Language Models on Parallel Kazakh, Russian, and English Exam Questions*.

> **STATUS: Working research archive; not a validated journal submission.**
> The original JSONL uses key `K067=A`, while the legacy Excel workbook and
> manuscript tables reflect `K067=D`. See [K067 decision](docs/K067_DECISION.md).
> Language-fidelity scores also depend on manual adjudication not yet encoded
> in the original analysis script. Do not cite the draft numerical results as
> independently verified without resolving these issues.

## What is here

- `data/UNT_dataset_v1.jsonl`: 600 translated question records (200 items × 3 languages).
- `data/raw_responses.jsonl`: 6,048 saved API calls (3 Nov 2026); includes full prompts and responses.
- `code/run.py`: original OpenRouter request script, with recorded model IDs and settings.
- `code/analyze.py`: original majority-vote scoring and analysis script.
- `code/check_integrity.py`: file-integrity and linkage checks.
- `results/summary_original.xlsx`: original legacy summary; not regenerated from the unmodified archived K067 key.
- `results/K067_sensitivity_accuracy.csv`: outcome sensitivity to different keys.
- `paper/manuscript_working.tex` and `.pdf`: revised working manuscript, **not** a journal-ready final.
- `docs/`: editorial checklist, source attribution register and discrepancy notes.

## Reproduce the original archived dataset scoring

Python 3.11+ recommended (tested versions recorded in `requirements.txt`).

```bash
python -m venv .venv
source .venv/bin/activate             # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python code/check_integrity.py
python code/analyze.py data/raw_responses.jsonl data/UNT_dataset_v1.jsonl results/recomputed_original_key_A
```

This re-computation **does not** call an LLM API and requires no API key or credits.
It writes `scored_calls.csv`, `scored_items.csv`, `tables.pkl` for archived key A.
`run.py` is included for methodological transparency; re-running the experiment
would make new paid API calls and is not needed to reproduce the saved results.

## How the experiment was performed

Five models were given matching multiple-choice questions in Kazakh, Russian and
English, using zero temperature and an answer-first prompt. Two calls were made
per model/question/language; a third was requested where the first two disagreed.
A total of 6,048 calls are saved, with 48 third runs. Original model identifiers,
per-call settings and timestamps are in the JSONL data.

## Manuscript and repository URL

GitHub repository URL: **TO BE ADDED AFTER CREATION**
Archived release DOI: **TO BE ADDED AFTER DEPOSIT**

Please do not submit the manuscript with placeholder links. Update the paper's
Data and Code Availability statement only with links that really work.

## Rights and attribution

The question content reportedly came from publicly accessible learning sites and
collections. It may still have copyright restrictions. Read [DATA_RIGHTS.md](DATA_RIGHTS.md).
The MIT license in `LICENSE_CODE` covers only the study authors' code, to the
extent they hold the rights. It does not license third-party questions or raw prompts.

## Citation

Use the paper title and author names from the final accepted manuscript. Formal
citation and DOI will be added only after a real repository release is archived.
