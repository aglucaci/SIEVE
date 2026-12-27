# Pre-specification — what was fixed before the data, and what was not

**Alexander G. Lucaci** — ORCID [0000-0002-6632-6156](https://orcid.org/0000-0002-6632-6156)
Extracted 27 December 2026 from the repository's own history.

This document answers one question: which analytic choices were fixed before
any real deposit was in hand, and which were made afterwards. It claims no
registration with a third party. What it offers instead is something a
registration does not — every statement below is checkable against this
repository with the command printed beside it, by anyone with a clone.

Where a choice was made after the data were seen, it is listed in section 3
rather than omitted. A pre-specification that reported only the favourable
half would be worth less than none.

## 1. The two dates

| event | commit | date |
|---|---|---|
| Specification committed | `a31907f` | **2026-11-08** |
| First real deposit canonicalised | `85b5d2c` | **2026-12-17** |

**39 days** separate them. The gates, priors, model ladder and primary model
all exist in the first commit; the first command that turns a published
deposit into the project's canonical tables appears in the second.

```bash
git log --reverse --format='%h %ad %s' --date=short | head -1
git log --format='%h %ad %s' --date=short -S'build-xiang' | tail -1
```

## 2. Fixed in advance, and unchanged when the data arrived

Everything in this section was written on 2026-11-08 and carried to the first
deposit **with no change to any number**.

| what | where | fixed as |
|---|---|---|
| Seven gates, all bounds | `config/qc_gates.yaml` | G1–G7, below |
| Primary model | `config/model_comparisons.yaml` | `primary_model: M3` |
| Model ladder M0–M5 | `config/model_comparisons.yaml` | nested, fixed terms |
| Priors | `config/priors.yaml` | unchanged |
| Three-state response | `scripts/.../qc/gates.py` | `unassessable_policy` |
| Depth floor | gate config | `min_effective_depth` |

The gate bounds as declared on 2026-11-08:

| gate | bound |
|---|---|
| G1 identifiers | orphan detections 0.0; libraries without host ≤ 0.02; hosts without site ≤ 0.05 |
| G2 biological structure | unknown pool status ≤ 0.20; unknown host species ≤ 0.10 |
| G3 detection validity | valid negatives ≥ 0.50; positive cells ≥ 20; unassessable ≤ 0.40 |
| G4 exposure | known habitat ≥ 0.70; libraries per habitat ≥ 15; sites per habitat ≥ 3 |
| G5 host overlap | overlapping species ≥ 2; libraries per overlapping species per habitat ≥ 2; overlap library fraction ≥ **0.30** |
| G6 sample dependence | libraries per host without grouping ≤ 1 |
| G7 viral classification | eligible lineages ≥ 5; unclassified ≤ 0.50 |

The 0.30 host-overlap floor matters most, because He misses it at 0.291. That
floor was set 39 days before anyone had computed He's overlap.

**Verify that no bound moved**, which is the whole claim of this section:

```bash
git diff a31907f 85b5d2c~1 -- config/qc_gates.yaml
```

The only difference it prints is one comment line, `EvoNexus` → `Sieve`. The
same check on `config/priors.yaml` and `config/model_comparisons.yaml` prints
only renamings — `bat` → `host`, and the package name. `primary_model: M3` is
untouched.

## 3. Changed, and when — the part that is not pre-specified

### 3.1 Between the specification and the data

**The study subject changed.** Commit `9c354b7` (2026-12-17) is titled
"Rename to Sieve and repoint the study from bats to rodents". The methodology
above survived that repoint without a numeric change, but the organism did
not, and `config/viral_filters.yaml` was rewritten with it (26 lines). The
lineage panel is therefore **not** pre-specified with respect to the deposits
analysed; the gates and the model are.

```bash
git show --format='%h %ad %s' --date=short -s 9c354b7
git diff a31907f 85b5d2c~1 -- config/viral_filters.yaml
```

### 3.2 After the data were seen

Four changes were made with the deposits in hand. Each is already disclosed
in `REVIEW_RESPONSE.md`; they are gathered here so that the pre-specification
and the departures from it sit on one page.

| change | commit | date | why |
|---|---|---|---|
| G4 and G5 reclassified from critical stops to informational warnings | `937eb76` | 2026-12-25 | design-sweep calibration showed overlap predicts bias and power smoothly, with no knee, so stopping at 29.1% while admitting 30.1% was not defensible |
| `--despite-gates` escape hatch added | `401bb6f` | 2026-12-18 | to fit a stopped deposit deliberately and label the result; superseded in practice by the row above |
| Rung M2H added to the ladder | revision | 2026-12-25 | the ladder confounded habitat with host × family; M2H separates them |
| Cambodia and Shandong contrasts corrected | revision | 2026-12-25 | peer review identified a restriction conditioning on the response, and a panel that was not virus-only |

The first of these is the consequential one: it changed He from a stopped
deposit to a warned one, and so changed what the paper reports. It was made
**after** He's 29.1% was known. The justification is a calibration against
864 synthetic fits rather than the one observed value, and the sweep is in
the repository — but the sequence is what it is, and a reader is entitled to
weigh it.

## 4. Never pre-specified

Stated so that nothing in section 2 is read more broadly than it should be.

- **The deposit set.** Which studies entered the survey was decided by
  screening passes between 2026-12-17 and 2026-12-25, with the data visible.
  The registry in `config/screening_candidates.yaml` records each verdict.
- **The fallback contrasts.** He's agricultural-versus-wild and Xiang's
  settlement-versus-greenspace were chosen once it was clear that neither
  deposit holds the target estimand. They are declared per dataset, but after
  the fact.
- **The figure set.** Figure order and content were revised on 2026-12-18 and
  again during peer review.

## 5. What this does not claim

This is an extraction, not a registration. It was written on 2026-12-27, after
the analysis, and its authority rests entirely on the commit history being
immutable and public. A reader who does not trust that should treat section 2
as unverified. The commands above are given so that trust is not required.
