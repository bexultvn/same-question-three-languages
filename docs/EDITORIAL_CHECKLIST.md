# Editorial checklist

## Resolved

- [x] K067 resolved: dataset key A retained; all results computed from this one key
      (27 Nov 2026, see `docs/K067_DECISION.md`).
- [x] README and manuscript consistency: README states the archive status, the K067 key
      and that the reported language-fidelity figure is the automatic score from
      `code/analyze.py`.
- [x] Journal selected: Journal of Problems in Computer Science and Information
      Technologies (Al-Farabi Kazakh National University); submitted November 2026.
- [x] Working manuscript removed from the public repository (double-blind review).

## Obsolete

- ~~Export final manual language-label annotations~~: the paper reports the automatic
  fidelity score, so no manual labels are needed by the pipeline.
- ~~Insert repository URL into `paper/manuscript_working.tex`~~: the manuscript is no
  longer kept in this repository.

## Open

- [ ] Reconcile 6,037 explained answers vs 6,048 raw calls and document 11 formula-only outputs.
- [ ] Check 13 truncated responses (`finish_reason = length`) and their impact.
- [ ] Fill `docs/SOURCE_REGISTER.csv` with original sources for all 200 questions.
- [ ] Verify the 41 adapted items and translation equivalence; do not claim external validation unless done.
- [ ] Verify references and recent multilingual benchmark literature (manuscript side).
- [ ] Remove any provisional comments or language from the final paper (manuscript side).
- [ ] Archive a tagged release in Zenodo (if appropriate) and add the real DOI.
