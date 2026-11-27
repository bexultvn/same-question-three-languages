# K067 answer key — decision record

**Item:** K067 (History). "What was one of the changes during the Bronze Age?"
Options: A) the existence of permanent settlements; B) the appearance of the bow and arrow;
C) the emergence of agriculture; D) the appearance of the first metal.

**Status:** RESOLVED (27 November 2026)

**Decision:** Key **A** is retained. This is the original key recorded in
`data/UNT_dataset_v1.jsonl` before data collection. It was not chosen on the basis of
model answers.

**Rationale** (standard school periodisation of Kazakhstan's prehistory):

- bow and arrow: Mesolithic (option B);
- agriculture and cattle breeding: Neolithic (option C);
- appearance of the first metal (copper): Eneolithic (Copper Age), which comes before the
  Bronze Age (option D);
- permanent settlements: characteristic of the Bronze Age (Andronovo culture) (option A).

Option D therefore belongs to the Eneolithic, not the Bronze Age.

**History:**

- An intermediate analysis workbook (`results/archive_superseded/summary_original.xlsx`)
  scored K067 with key D. This was a discrepancy with the dataset key. It has been
  superseded and is kept only as a record.
- An earlier sensitivity analysis comparing key A and key D
  (`results/archive_superseded/K067_sensitivity_accuracy.csv`) showed that the per-model
  Cochran Q conclusions did not change.
- All current results are computed by `code/analyze.py` from the dataset key (K067 = A).
  The raw data files have not been modified.
