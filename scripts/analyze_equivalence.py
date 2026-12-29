#!/usr/bin/env python
"""What size of habitat effect do these data actually rule out?

The paper reports five contrasts that do not exclude zero and says so. That
is the honest reading, but on its own it is the weakest form a null result
can take: "we did not find an effect" is a statement about the study, not
about the world. A reader deciding whether to mount the sampling campaign
this paper calls for needs the other half -- not whether an effect was
found, but how large an effect would have survived if one were there.

So this inverts the question. For each fitted deposit it reports the
smallest symmetric bound B for which the posterior puts 95% of its mass
inside [-B, +B]. That is the equivalence bound: at 95% posterior
probability the habitat contrast is no larger than B in either direction.
It converts "nothing was found" into "anything bigger than B would have
shown", which is a claim about the world and is falsifiable.

Two cautions, both of which belong in any sentence that quotes these
numbers. First, a bound is only as good as the design behind it: a deposit
that could not have detected its own estimated effect produces a wide
bound, and a wide bound rules out nothing of interest. The design sweep
(results/simulation/design.parquet) is what says which of these are worth
quoting. Second, the bound is on the deposit's OWN declared contrast, and
section 3.11 of the manuscript is explicit that those contrasts are not
the same quantity. They are not pooled here, and should not be.

Nothing is refitted. This reads the posterior draws the Bayesian stage
already wrote and summarises them, so it cannot disagree with Figure 1.

Run:  PYTHONPATH=scripts python scripts/analyze_equivalence.py
      Progress goes to stderr, the result to stdout as JSON.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path("results/cross_deposit")

#: Where each fitted deposit keeps its contrast posterior. The two
#: library-level deposits store it under `bayesian/`, the three stratum
#: deposits under `analysis/`, and all five name the column `difference`.
SOURCES = {
    "he2022_game_animals": "bayesian/habitat_contrast_draws.parquet",
    "wuhan_shenzhen_megacities": "bayesian/habitat_contrast_draws.parquet",
    "shandong_vector_surveillance": "analysis/contrast_draws.parquet",
    "cambodia_rodent_interfaces": "analysis/contrast_draws.parquet",
    "madagascar_marojejy_landuse": "analysis/contrast_draws.parquet",
}

#: Reference widths, on the probability-difference scale the contrasts use.
#: These are not thresholds the analysis depends on -- the equivalence
#: bound below is read off the posterior and needs no threshold at all --
#: but a reader wants to know how much mass sits inside a stated region,
#: so three are reported rather than one chosen.
ROPES = (0.005, 0.01, 0.02)


def hdi(draws: np.ndarray, mass: float = 0.95) -> tuple[float, float]:
    """The shortest interval holding `mass` of the draws."""
    x = np.sort(draws)
    n = len(x)
    k = int(np.floor(mass * n))
    if k < 1 or k >= n:
        return float(x[0]), float(x[-1])
    widths = x[k:] - x[:n - k]
    i = int(np.argmin(widths))
    return float(x[i]), float(x[i + k])


def equivalence_bound(draws: np.ndarray, mass: float = 0.95) -> float:
    """The smallest B with at least `mass` of the posterior in [-B, B].

    Read directly off the distribution of |contrast|: its `mass` quantile
    is by construction the tightest symmetric region holding that much.
    """
    return float(np.quantile(np.abs(draws), mass))


def summarise(name: str, draws: np.ndarray) -> dict:
    lo, hi = hdi(draws)
    bound = equivalence_bound(draws)
    mean = float(draws.mean())
    return {
        "deposit": name,
        "n_draws": len(draws),
        "posterior_mean": mean,
        "hdi_95": [lo, hi],
        "excludes_zero": bool(lo > 0 or hi < 0),
        "p_direction": float(max((draws > 0).mean(), (draws < 0).mean())),
        "equivalence_bound_95": bound,
        "rope_mass": {str(r): float((np.abs(draws) <= r).mean())
                      for r in ROPES},
        "reading": (
            f"At 95% posterior probability the contrast lies within "
            f"{bound:.4f} of zero in either direction."),
    }


def collect() -> list[dict]:
    rows = []
    for name, rel in SOURCES.items():
        path = Path("results") / name / rel
        if not path.exists():
            print(f"  {name}: no draws at {path}, skipped", file=sys.stderr)
            continue
        frame = pd.read_parquet(path)
        if "difference" not in frame.columns:
            print(f"  {name}: no 'difference' column, skipped",
                  file=sys.stderr)
            continue
        draws = frame["difference"].to_numpy(dtype=float)
        draws = draws[np.isfinite(draws)]
        if len(draws) < 100:
            print(f"  {name}: only {len(draws)} usable draws, skipped",
                  file=sys.stderr)
            continue
        print(f"  {name}: {len(draws)} draws", file=sys.stderr)
        rows.append(summarise(name, draws))
    return rows


def main() -> int:
    print("reading the contrast posteriors", file=sys.stderr)
    rows = collect()
    if not rows:
        print("no fitted deposits found; run the analyses first",
              file=sys.stderr)
        return 1

    widest = max(rows, key=lambda r: r["equivalence_bound_95"])
    tightest = min(rows, key=lambda r: r["equivalence_bound_95"])
    result = {
        "deposits": rows,
        "tightest_bound": {"deposit": tightest["deposit"],
                           "bound": tightest["equivalence_bound_95"]},
        "widest_bound": {"deposit": widest["deposit"],
                         "bound": widest["equivalence_bound_95"]},
        "reading": (
            "These are bounds on each deposit's own declared contrast, and "
            "those contrasts are different quantities (manuscript section "
            "3.11). They are deliberately not pooled. A bound says what "
            "would have shown had it been there; whether that is a useful "
            "statement depends on the design behind it, which is what the "
            "design sweep reports."),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "equivalence.json").write_text(json.dumps(result, indent=2))
    pd.DataFrame(rows).to_parquet(OUT / "equivalence.parquet", index=False)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
