"""What the five fitted deposits are, and how a stratum analysis is run.

Three facts about the deposits were written out separately in each script
that needed them: where a deposit keeps its contrast posterior, what that
contrast actually compares, and the sequence of steps a stratum-level
analysis runs. The first two had already been copied between
analyze_heterogeneity.py and analyze_equivalence.py, and the third was
byte-identical in analyze_cambodia.py and analyze_shandong.py and differed
in analyze_madagascar.py only in that its variants carry fitting arguments.

Copies of a fact do not stay equal. A sixth deposit, or a deposit whose
posterior moves, has to be edited in each copy, and nothing fails if one is
missed: the script goes on reporting four deposits where there are five,
and its output looks exactly as it should.
"""
from __future__ import annotations

import json
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

import pandas as pd

RESULTS = Path("results")

#: Where each fitted deposit keeps its contrast posterior. The two
#: library-level deposits store it under `bayesian/`, the three stratum
#: deposits under `analysis/`, and all five name the column `difference`.
CONTRAST_SOURCES = {
    "he2022_game_animals": "bayesian/habitat_contrast_draws.parquet",
    "wuhan_shenzhen_megacities": "bayesian/habitat_contrast_draws.parquet",
    "shandong_vector_surveillance": "analysis/contrast_draws.parquet",
    "cambodia_rodent_interfaces": "analysis/contrast_draws.parquet",
    "madagascar_marojejy_landuse": "analysis/contrast_draws.parquet",
}

#: What each deposit's contrast actually compares. Carried into every
#: output that quotes one of these numbers, because they are five different
#: quantities and a reader meeting them side by side will assume otherwise.
ESTIMAND = {
    "he2022_game_animals":
        "settlement minus agricultural, library carries a lineage",
    "wuhan_shenzhen_megacities":
        "settlement minus greenspace, library carries a lineage",
    "shandong_vector_surveillance":
        "settlement minus non-built (farmland), animal positive",
    "cambodia_rodent_interfaces":
        "settlement minus non-built (farmland), animal positive",
    "madagascar_marojejy_landuse":
        "settlement minus non-built (includes protected forest), "
        "animal positive",
}


def contrast_path(key: str) -> Path:
    """Where `key` keeps its contrast draws, whether or not they exist."""
    return RESULTS / key / CONTRAST_SOURCES[key]


def run_stratum_analysis(
    load: Callable[[], pd.DataFrame],
    fit: Callable[..., dict[str, Any]],
    variants: Callable[[pd.DataFrame], Iterable[tuple]],
    out: Path,
    seed: int,
    width: int = 36,
    flag_unconverged: bool = False,
    primary: Callable[[pd.DataFrame], pd.DataFrame] | None = None,
) -> int:
    """Fit a stratum deposit, then refit it once per sensitivity variant.

    `variants` yields either (name, frame) or (name, frame, kwargs); the
    third form is what the Madagascar analysis needs, because its variants
    change the quadrature as well as the rows.

    `primary` restricts the rows the headline fit is estimated on. Without
    it the headline is the whole loaded frame, which is what every deposit
    but Shandong wants. Shandong publishes a mixed bacterial and viral
    panel, and a contrast fitted over the whole of it is a pathogen
    association rather than a virome one, so its headline is the viral
    rows alone.
    """
    frame = load()
    res = fit(primary(frame) if primary is not None else frame)
    (out / "analysis").mkdir(parents=True, exist_ok=True)
    draws = res.pop("draws")
    beta, levels = res.pop("beta"), res["levels"]
    pd.DataFrame(draws).to_parquet(out / "analysis" / "contrast_draws.parquet")
    pd.DataFrame(beta, columns=levels).to_parquet(
        out / "analysis" / "habitat_log_odds_draws.parquet")
    (out / "analysis" / "contrast.json").write_text(json.dumps(res, indent=2))

    rows = []
    for variant in variants(frame):
        name, sub = variant[0], variant[1]
        kwargs = variant[2] if len(variant) > 2 else {}
        r = fit(sub, seed=seed, **kwargs)
        rows.append({
            "variant": name, "n_cells": len(sub),
            "difference": r["difference_mean"],
            "low": r["hdi_95_low"], "high": r["hdi_95_high"],
            "p_direction": r["p_direction"],
            "converged": r["convergence"]["passes"],
            "crosses_zero": bool(r["hdi_95_low"] <= 0.0 <= r["hdi_95_high"]),
        })
        note = ("" if r["convergence"]["passes"] or not flag_unconverged
                else "  NOT CONVERGED")
        print(f"  {name:{width}} {r['difference_mean']:+.4f} "
              f"[{r['hdi_95_low']:+.4f}, {r['hdi_95_high']:+.4f}]{note}")
    pd.DataFrame(rows).to_parquet(out / "analysis" / "sensitivity.parquet",
                                  index=False)
    print(json.dumps(res, indent=2))
    return 0
