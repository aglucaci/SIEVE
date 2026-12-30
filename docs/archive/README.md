# Archive

Nothing in this folder is part of the Frontiers submission. It is kept so the
record of what the analysis once claimed, and what changed, stays in the
repository rather than only in the git history.

| File | What it is |
|---|---|
| `MANUSCRIPT.md` | The superseded earlier draft, banner-marked "do not cite". Peer review found errors in it that changed two reported conclusions, including a wrong dismissal of Guillebaud's positive habitat association. The corrections are traced in `REVIEW_RESPONSE.md`. |
| `MANUSCRIPT.docx` | The Word build of that draft, produced by `scripts/make_manuscript_docx.py`. |
| `METHODS_DRAFT.md` | The methods prose as it was drafted, before it was rewritten into section 2 of the Word manuscript. |
| `RESULTS_DRAFT.md` | The results prose, likewise, before section 3. Still read by `tests/test_manuscript_claims.py`, which uses it to pin stale assertions that must not come back. |
| `FIGURE_PLAN.md` | What each figure was meant to show, and the one panel that departs from the plan. `config/figures.yaml` points here for the reasoning behind the figure order. |
| `PRE_SPECIFICATION.md` | What was fixed in advance of looking at the data: the gates, the model ladder, the estimands. The record that the analysis was not tuned after the fact. |
| `REVIEW_RESPONSE.md` | The response to peer review, item by item, including the two items that remain outstanding and why. |

The live submission is `../FRONTIERS_MANUSCRIPT.docx`, with
`../SUPPLEMENTARY.docx`, `../SUPPLEMENTARY_TABLE_S1.docx` and
`../COVER_LETTER.docx`.

These are the drafts the submission was written from, not the submission.
They moved here on 2026-12-30 so that `docs/` holds the four Word documents
and the documentation of the code, and nothing a reader has to sort through.
What stayed in `docs/` describes the pipeline rather than the paper:
`DATA_SOURCES.md`, `DATA_DICTIONARY.md`, `STATISTICAL_METHODS.md`,
`WORKFLOW.md` and `REPRODUCIBILITY.md`, with `SUBMISSION.md` as the manifest.

Archived is not unchecked. `tests/test_figures.py` reads `MANUSCRIPT.md` to
pin the supplementary figure numbering scheme, `tests/test_bibliography.py`
checks its ORCID against the other documents, and
`tests/test_manuscript_claims.py` reads `RESULTS_DRAFT.md`. A file here can
still fail the build.
