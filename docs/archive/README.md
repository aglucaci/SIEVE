# Archive

Nothing in this folder is part of the Frontiers submission. It is kept so the
record of what the analysis once claimed, and what changed, stays in the
repository rather than only in the git history.

| File | What it is |
|---|---|
| `MANUSCRIPT.md` | The superseded earlier draft, banner-marked "do not cite". Peer review found errors in it that changed two reported conclusions, including a wrong dismissal of Guillebaud's positive habitat association. The corrections are traced in `../REVIEW_RESPONSE.md`. |
| `MANUSCRIPT.docx` | The Word build of that draft, produced by `scripts/make_manuscript_docx.py`. |

The live submission is `../FRONTIERS_MANUSCRIPT.docx`, with
`../SUPPLEMENTARY.docx`, `../SUPPLEMENTARY_TABLE_S1.docx` and
`../COVER_LETTER.docx`.

The draft is still read by the test suite: `tests/test_figures.py` uses it to
pin the supplementary figure numbering scheme, and `tests/test_bibliography.py`
checks its ORCID against the other documents. Superseded is not unchecked.
