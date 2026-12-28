#!/usr/bin/env python
"""Is the Xiang exclusion of zero a result, or a property of the sampler?

At 500 post-warmup draws the settlement-versus-greenspace contrast excluded
zero. At the converged 1,000-draw setting it does not. That is either a fact
about the data or a fact about how long the chains ran, and a single run at
each length cannot tell the two apart: one chain wandering is indistinguishable
from a threshold effect.

So this refits the primary model over a grid of draw counts crossed with
sampler seeds, and records the standardised contrast and the convergence
metrics from each fit. If the exclusion is a property of the data it should
appear at every seed once the chains are long enough. If it is sampling noise
it should appear and vanish across seeds at short chain lengths and settle as
they grow.

Writes ``draw_sensitivity.parquet`` beside the deposit's other Bayesian
artifacts. This refits a real deposit: the rows are real estimates, and the
synthetic-data rules that govern scripts/simulate_study.py do not apply here.

    python scripts/draw_sensitivity.py --dataset wuhan_shenzhen_megacities
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from sieve.bayesian.contrast import habitat_contrast  # noqa: E402
from sieve.bayesian.design import build_design  # noqa: E402
from sieve.bayesian.diagnostics import convergence_report  # noqa: E402
from sieve.bayesian.fit import fit_model  # noqa: E402
from sieve.core.config import load_config, resolve_variant  # noqa: E402
from sieve.core.io import read_table  # noqa: E402
from sieve.core.run_record import record_environment  # noqa: E402

DRAWS_GRID = [250, 500, 1000, 2000]
# Six, not four. The published table and section 3.6 both describe 24 fits --
# four chain lengths by six seeds -- but this default held four seeds, so the
# artifact had been produced by passing the six explicitly and the default
# silently disagreed with the paper. Running the script the obvious way then
# overwrote a 24-fit artifact with a 16-fit one. The default now reproduces
# what the manuscript describes.
SEEDS = [20250101, 20250202, 20250303, 20250404, 20250505, 20250606]


def _refuse_to_shrink(root: Path, n_fits: int, overwrite: bool) -> None:
    """Do not replace a larger published grid with a smaller one in silence.

    The simulation studies carry this guard because a longer run once
    overwrote a shorter one and the manuscript carried the stale figure. The
    same thing happened here in the other direction: run with the defaults of
    the day, this script replaced a 24-fit table with a 16-fit one, and
    nothing said so. Section 3.6 counts those fits out loud.
    """
    record_path = root / "bayesian" / "run_record_draw_sensitivity.json"
    if not record_path.exists() or overwrite:
        return
    try:
        previous = int(json.loads(record_path.read_text(encoding="utf-8"))["n_fits"])
    except (ValueError, OSError, KeyError, TypeError):
        return
    if previous > n_fits:
        raise SystemExit(
            f"refusing to replace a {previous}-fit grid with a {n_fits}-fit "
            f"one. Pass --overwrite if that is what you mean; otherwise give "
            f"--draws and --seeds explicitly. Anything already written from "
            f"the existing table is now stale and must be rechecked."
        )


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dataset", default="wuhan_shenzhen_megacities")
    ap.add_argument("--model", default=None, help="default: the primary model")
    ap.add_argument("--chains", type=int, default=4)
    ap.add_argument("--cores", type=int, default=1)
    ap.add_argument("--draws", type=int, nargs="*", default=DRAWS_GRID)
    ap.add_argument("--seeds", type=int, nargs="*", default=SEEDS)
    ap.add_argument("--overwrite", action="store_true",
                    help="replace an existing table even if it holds more fits")
    args = ap.parse_args()

    root = ROOT / "results" / args.dataset
    frame = read_table(root / "matrix" / "analysis_frame_lineage")
    comparisons = load_config("model_comparisons")
    model = args.model or comparisons.get("primary_model", "M3")
    terms = comparisons["models"][model]["terms"]
    priors_cfg = load_config("priors")
    priors = resolve_variant(priors_cfg, priors_cfg["default"])
    gates = priors_cfg.get("convergence_gates") or {}

    modelled = frame.dropna(subset=["y"]).copy()
    design = build_design(modelled, terms, model_name=model)

    rows: list[dict] = []
    total = len(args.draws) * len(args.seeds)
    k = 0
    for draws in args.draws:
        for seed in args.seeds:
            k += 1
            t0 = time.time()
            print(f"  fit {k}/{total}: draws={draws} seed={seed}", file=sys.stderr)
            sampler = {"draws": draws, "tune": draws, "chains": args.chains,
                       "cores": args.cores, "seed": seed}
            fit = fit_model(design, priors, sampler=sampler, store_log_lik=False)
            contrast = habitat_contrast(fit, modelled, seed=seed)
            if contrast.get("status") != "ok":
                raise RuntimeError(f"contrast unavailable: {contrast.get('reason')}")
            table = contrast["table"]
            diff = table[table["quantity"].str.startswith("standardized difference")].iloc[0]
            conv = convergence_report(fit, gates)
            metrics = conv.get("metrics", {})
            rows.append({
                "dataset": args.dataset,
                "model": model,
                "draws_per_chain": draws,
                "tune": draws,
                "chains": args.chains,
                "seed": seed,
                "mean_difference": float(diff["mean"]),
                "hdi_95_low": float(diff["hdi_95_low"]),
                "hdi_95_high": float(diff["hdi_95_high"]),
                "excludes_zero": bool(diff["hdi_95_low"] > 0 or diff["hdi_95_high"] < 0),
                "p_direction_positive": float(diff["p_direction_positive"]),
                "max_rhat": metrics.get("max_rhat"),
                "min_ess_bulk": metrics.get("min_ess_bulk"),
                "min_ess_tail": metrics.get("min_ess_tail"),
                "divergence_fraction": metrics.get("divergence_fraction"),
                "converged": bool(conv.get("passed")),
                "seconds": round(time.time() - t0, 1),
            })

    table = pd.DataFrame(rows)
    out = root / "bayesian" / "draw_sensitivity.parquet"
    _refuse_to_shrink(root, len(table), args.overwrite)
    table.to_parquet(out, index=False)
    # This table is the whole evidence for section 3.6 -- that the one
    # apparent positive was a property of the sampler and not of the data --
    # and it is read by Figure 5D. It built its record by hand and recorded no
    # provenance, so nothing beside it could say which code produced it.
    record = {
        "synthetic": False,
        "dataset": args.dataset,
        "model": model,
        "sieve_version": __import__("sieve").__version__,
        "environment": record_environment(),
        "draws_grid": list(args.draws),
        "seeds": list(args.seeds),
        "chains": args.chains,
        "n_fits": len(table),
        "question": ("Whether the exclusion of zero at 500 draws is a property "
                     "of the data or of the sampler."),
    }
    (root / "bayesian" / "run_record_draw_sensitivity.json").write_text(
        json.dumps(record, indent=2), encoding="utf-8")
    print(json.dumps({"wrote": str(out), "rows": len(table),
                      "excludes_zero": int(table.excludes_zero.sum())}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
