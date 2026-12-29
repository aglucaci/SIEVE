#!/usr/bin/env python
"""If one of these designs HAD excluded zero, what would it have been worth?

Power is the question usually asked of a design, and the sweep already
answers it: at the effect these deposits themselves estimate, none of the
designs tested reaches 80%. But power is not the only thing a thin design
costs, and it is not the most damaging one. A study that is underpowered
does not simply fail quietly. Conditional on crossing the line it was
judged by, it reports an effect larger than the truth, and sometimes of
the wrong sign, because only the draws far from zero get over the bar.

Those are Gelman and Carlin's Type M (magnitude) and Type S (sign) errors,
and they are what makes an underpowered literature worse than an empty
one. They matter here specifically: this paper's own reading of the field
is that published habitat associations in virome data rest on designs of
roughly this shape, so the exaggeration a design of this shape produces is
not a hypothetical.

Both are read off the same sweep that produced the power grid, with no
refitting. For every design cell, among the replicates whose interval
excluded zero: Type M is the mean absolute estimate divided by the true
effect, and Type S is the share of them whose sign is wrong.

A cell where nothing excluded zero reports nulls rather than a number,
because the quantity is conditional on an exclusion that never happened.

Run:  PYTHONPATH=scripts python scripts/analyze_design_errors.py
      Progress goes to stderr, the result to stdout as JSON.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

SWEEP = Path("results/simulation/design.parquet")
OUT = Path("results/simulation")


def cell(frame: pd.DataFrame, truth: float) -> dict:
    """Type M and Type S for one design cell at one true effect."""
    won = frame[frame["excludes_zero"]]
    out = {
        "replicates": len(frame),
        "excluded_zero": len(won),
        "power": float(frame["excludes_zero"].mean()),
    }
    if len(won) == 0 or truth == 0:
        out["type_m"] = None
        out["type_s"] = None
        out["note"] = ("no replicate excluded zero" if len(won) == 0 else
                       "true effect is zero, so neither ratio is defined")
        return out
    est = won["beta_mean"].to_numpy(dtype=float)
    out["type_m"] = float(np.abs(est).mean() / abs(truth))
    out["type_s"] = float((np.sign(est) != np.sign(truth)).mean())
    out["note"] = (
        f"an exclusion from this cell reports {out['type_m']:.1f}x the "
        f"true effect on average")
    return out


def main() -> int:
    if not SWEEP.exists():
        print(f"no sweep at {SWEEP}; run the design stage first",
              file=sys.stderr)
        return 1
    print(f"reading {SWEEP}", file=sys.stderr)
    sweep = pd.read_parquet(SWEEP)

    rows = []
    keys = ["beta_U_true", "libraries_per_arm", "host_overlap_target"]
    for (truth, n, overlap), frame in sweep.groupby(keys):
        row = {"beta_U_true": float(truth), "libraries_per_arm": int(n),
               "host_overlap_target": float(overlap)}
        row.update(cell(frame, float(truth)))
        rows.append(row)
    print(f"  {len(rows)} design cells", file=sys.stderr)

    scored = [r for r in rows if r["type_m"] is not None]
    worst = max(scored, key=lambda r: r["type_m"]) if scored else None
    best = min(scored, key=lambda r: r["type_m"]) if scored else None
    result = {
        "cells": rows,
        "worst_exaggeration": worst,
        "least_exaggeration": best,
        "reading": (
            "Type M is the factor by which an exclusion overstates the "
            "truth; Type S is how often it gets the sign wrong. Both are "
            "conditional on excluding zero, which is the state a published "
            "claim is in. A design can be honest and still produce only "
            "exaggerated positives, which is why low power is not merely "
            "a missed-opportunity cost."),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "design_errors.json").write_text(json.dumps(result, indent=2))
    pd.DataFrame(rows).to_parquet(OUT / "design_errors.parquet", index=False)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
