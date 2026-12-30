"""Stratum-level habitat contrast for Sun et al. 2024 (Shandong).

This deposit is NOT part of the library-level pipeline and its result must not
be pooled with He or Xiang. The unit here is a published habitat stratum, not
a sequencing library, so the quantity estimated is the probability that an
*animal* screened in a habitat tests positive for a pathogen -- not the
probability that a library carries a lineage. The two are different estimands
over different denominators and only look alike written down.

What makes it worth fitting at all is that Table 1 publishes all three states
this project insists on: positives, the number of animals actually screened,
and one explicit "no testing was conducted" that is carried as `unassessable`
and dropped from the likelihood rather than read as a zero.

The sensitivity variants are produced by `variants` and written by `main`,
so `sensitivity.parquet` is reproducible from this script alone.

Run:  PYTHONPATH=scripts python scripts/analyze_shandong.py
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from sieve.deposits import run_stratum_analysis

SEED = 20250101
OUT = Path("results/shandong_vector_surveillance")
REF, EXPOSED = "non_built", "settlement"
# Table 1 carries exactly one "no testing was conducted" cell: Francisella
# tularensis in the non-built arm. It is dropped from the likelihood rather
# than read as a zero, and `load` asserts the count still holds.
N_UNASSESSABLE = 1


def load() -> pd.DataFrame:
    f = OUT / "processed" / "shandong_table1_detections.parquet"
    d = pd.read_parquet(f)
    # Unassessable cells never enter the likelihood. This is the whole point
    # of the three-state response, and it is one real cell here.
    assert int((d.detection == "unassessable").sum()) == N_UNASSESSABLE
    kept = d[d.detection != "unassessable"].copy()
    kept["n_positive"] = kept["n_positive"].astype(int)
    return kept


def variants(frame: pd.DataFrame) -> list[tuple[str, pd.DataFrame]]:
    """Each variant is a restriction a sceptical reader would ask for.

    These were previously produced by hand, so `sensitivity.parquet` could
    not be regenerated from anything in the repository -- the defect this
    function exists to close. The names and the restrictions are the ones
    the manuscript already reports.
    """
    # Pathogens with no positive in any habitat carry no information about a
    # habitat difference and are held up only by the shrunk baseline.
    allzero = sorted(
        frame.groupby("pathogen")["n_positive"].sum().loc[lambda s: s == 0].index)
    assert len(allzero) == 2, allzero
    # The settlement arm pools two published habitats of very different size
    # (about 1,300 rural animals against about 90 urban). These two variants
    # ask what the contrast looks like when settlement is only one of them.
    rural = "Rural residential areas"
    urban = "Urban residential areas"
    # The published panel is 2 viruses and 5 bacteria. A contrast fitted over
    # the whole panel is a pathogen-detection association, not a virome one,
    # so the virus-only restriction is not an afterthought among the
    # sensitivity rows: it is the only row of this deposit that answers the
    # question the rest of the manuscript asks, and it is the primary fit.
    # The whole panel is kept as a sensitivity row rather than dropped,
    # because the difference between the two is itself the finding.
    viruses = frame[frame.pathogen_kind == "virus"]
    assert viruses.pathogen.nunique() == 2, sorted(viruses.pathogen.unique())
    return [
        ("viruses only (primary)", viruses),
        ("all pathogens", frame),
        ("bacteria only", frame[frame.pathogen_kind == "bacterium"]),
        ("drop Hantavirus", frame[frame.pathogen != "Hantavirus"]),
        ("drop the two all-zero pathogens",
         frame[~frame.pathogen.isin(allzero)]),
        ("urban residential only as settlement",
         frame[frame.habitat_published != rural]),
        ("rural residential only as settlement",
         frame[frame.habitat_published != urban]),
    ]


def fit(frame: pd.DataFrame, seed: int = SEED) -> dict:
    import arviz as az
    import pymc as pm

    levels = [v for v in (REF, "industrial", EXPOSED)
              if v in set(frame["habitat"])]
    hab = pd.Categorical(frame["habitat"], categories=levels)
    path = pd.Categorical(frame["pathogen"])
    h_idx, p_idx = hab.codes, path.codes
    n_h, n_p = len(levels), len(path.categories)

    with pm.Model():
        # Pathogen baselines are shrunk towards a common mean: two of the
        # seven have no positives anywhere, and an unpooled intercept for
        # those is unidentified.
        mu = pm.Normal("mu", 0.0, 1.5)
        sigma = pm.HalfNormal("sigma", 1.0)
        z = pm.Normal("z", 0.0, 1.0, shape=n_p)
        alpha = pm.Deterministic("alpha", mu + sigma * z)
        # Habitat is a fixed effect with non_built as the reference level.
        beta = pm.Normal("beta", 0.0, 1.5, shape=n_h - 1)
        beta_full = pm.Deterministic(
            "beta_full", pm.math.concatenate([[0.0], beta]))
        eta = alpha[p_idx] + beta_full[h_idx]
        pm.Binomial("obs", n=frame["n_screened"].to_numpy(),
                    p=pm.math.sigmoid(eta),
                    observed=frame["n_positive"].to_numpy())
        idata = pm.sample(draws=1000, tune=1000, chains=4, cores=1,
                          target_accept=0.9, random_seed=seed,
                          progressbar=False)

    post = idata.posterior
    a = post["alpha"].values.reshape(-1, n_p)
    b = post["beta_full"].values.reshape(-1, n_h)

    def standardized(level: str) -> np.ndarray:
        """g-computation: every pathogen evaluated as if in this habitat,
        averaged over the pathogen panel, as the library model does."""
        j = list(hab.categories).index(level)
        return 1.0 / (1.0 + np.exp(-(a + b[:, [j]]))).mean(axis=1)

    p_exp, p_ref = standardized(EXPOSED), standardized(REF)
    diff = p_exp - p_ref
    summ = az.summary(idata, var_names=["beta", "mu", "sigma"])
    conv = {
        "max_rhat": float(summ["r_hat"].max()),
        "min_ess_bulk": float(summ["ess_bulk"].min()),
        "min_ess_tail": float(summ["ess_tail"].min()),
    }
    conv["passes"] = bool(conv["max_rhat"] <= 1.01
                          and conv["min_ess_bulk"] >= 400
                          and conv["min_ess_tail"] >= 400)

    def hdi(x):
        lo, hi = az.hdi(x, hdi_prob=0.95)
        return float(lo), float(hi)

    lo, hi = hdi(diff)
    return {
        "contrast": {"exposed": EXPOSED, "reference": REF},
        "standardized_exposed": float(p_exp.mean()),
        "standardized_reference": float(p_ref.mean()),
        "difference_mean": float(diff.mean()),
        "hdi_95_low": lo, "hdi_95_high": hi,
        "p_direction": float(max((diff > 0).mean(), (diff < 0).mean())),
        "convergence": conv,
        "n_cells": len(frame),
        "n_unassessable_dropped": int(N_UNASSESSABLE),
        "draws": {"exposed": p_exp, "reference": p_ref, "difference": diff},
        "levels": list(hab.categories),
        "beta": b,
        "pathogens": list(path.categories),
    }


def primary(frame: pd.DataFrame) -> pd.DataFrame:
    """The headline fit is the two viral pathogens, not the whole panel."""
    return frame[frame.pathogen_kind == "virus"]


def main() -> int:
    return run_stratum_analysis(load, fit, variants, OUT, SEED,
                                width=36,
                                flag_unconverged=False,
                                primary=primary)


if __name__ == "__main__":
    raise SystemExit(main())
