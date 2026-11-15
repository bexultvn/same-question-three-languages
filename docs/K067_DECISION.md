# K067 answer-key discrepancy — unresolved, disclose before submission

The original dataset and all raw model call records record `K067` answer **A**.
The existing `summary.xlsx` and the manuscript numerical tables instead reflect
an answer-key change to **D**. Recomputing the archived original input with
`analyze.py` therefore does not yield the figures reported in the working paper.
The side-by-side accuracy comparison is in `results/K067_sensitivity_accuracy.csv`.

**Required editorial decision (do not select on the basis of model votes):**
1. Locate the original source and a defensible key, ideally reviewed by a subject expert.
2. If a single correct answer is not justifiable, exclude K067 from primary analysis
   and report both A-key and D-key results as sensitivity analyses.
3. Document decision dates and rationale and regenerate **all** tables and manuscript
   statements from one canonical scoring rule.
4. Keep archived original raw files immutable; never rewrite experimental records
   to conceal an after-the-fact decision.

This package intentionally presents the manuscript as a **working draft, not a
submission-ready version**.
