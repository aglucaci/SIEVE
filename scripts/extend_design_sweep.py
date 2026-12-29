#!/usr/bin/env python
"""How much sampling would actually be enough?

The committed design sweep stops at 120 libraries per arm, and at the
effect these deposits themselves estimate it never reaches 80% power --
the best cell in the whole grid reaches 25%. That is enough to establish
the paper's claim, which is that the existing deposits could not have
answered the question. It is not enough to answer the question a reader
asks next, which is what WOULD be enough. "More than anything tested"
is not a study design.

So this runs the same study over a grid that continues past the existing
one, at the effect size that matters rather than at a doubled one, and
reports the smallest arm size reaching 80% at each overlap.

It deliberately does not touch results/simulation/design.parquet or
config/simulation.yaml. The committed sweep is what Figure S3 and the
manuscript's numbers are read from, and regenerating it under them for a
question they do not ask is how a figure and its caption come apart. The
extended grid is a separate run, in a separate directory, from a config
written to a temporary file.

Run:  PYTHONPATH=scripts python scripts/extend_design_sweep.py
      [--arms 120,240,480,960] [--overlap 0.29,0.80] [--beta 0.35]
      [--replicates 24] [--out results/simulation/extended]
      Progress goes to stderr, the result to stdout as JSON.
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parent.parent
TARGET = 0.80


def build_config(arms: list[int], overlap: list[float],
                 beta: list[float], dest: Path) -> Path:
    cfg = yaml.safe_load((ROOT / "config" / "simulation.yaml").read_text())
    cfg["design"]["libraries_per_arm_grid"] = arms
    cfg["design"]["host_overlap_grid"] = overlap
    cfg["design"]["beta_U_grid"] = beta
    dest.write_text(yaml.safe_dump(cfg, sort_keys=False))
    return dest


def smallest_sufficient(frame: pd.DataFrame) -> list[dict]:
    """The smallest arm size reaching the target, per overlap and effect."""
    out = []
    grouped = frame.groupby(["beta_U_true", "host_overlap_target",
                             "libraries_per_arm"])
    power = grouped["excludes_zero"].mean().reset_index()
    for (beta, ov), sub in power.groupby(["beta_U_true",
                                          "host_overlap_target"]):
        ok = sub[sub["excludes_zero"] >= TARGET].sort_values(
            "libraries_per_arm")
        row = {"beta_U_true": float(beta), "host_overlap_target": float(ov),
               "power_by_arm": {int(r.libraries_per_arm):
                                float(r.excludes_zero)
                                for r in sub.itertuples()}}
        if len(ok):
            row["smallest_sufficient_arm"] = int(
                ok["libraries_per_arm"].iloc[0])
        else:
            row["smallest_sufficient_arm"] = None
            row["note"] = ("no arm size in this grid reaches "
                           f"{TARGET:.0%}")
        out.append(row)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arms", default="120,240,480,960")
    ap.add_argument("--overlap", default="0.29,0.80")
    ap.add_argument("--beta", default="0.35")
    ap.add_argument("--replicates", type=int, default=24)
    ap.add_argument("--draws", type=int, default=600)
    ap.add_argument("--out", default="results/simulation/extended")
    args = ap.parse_args()

    arms = [int(x) for x in args.arms.split(",")]
    overlap = [float(x) for x in args.overlap.split(",")]
    beta = [float(x) for x in args.beta.split(",")]

    sys.path.insert(0, str(ROOT / "scripts"))
    from sieve.core.config import load_config
    from sieve.simulation import StudySettings, run_study

    priors_cfg = load_config("priors")
    priors = priors_cfg["variants"][priors_cfg["default"]]

    cells = len(arms) * len(overlap) * len(beta)
    print(f"extended grid: {cells} cells x {args.replicates} replicates "
          f"= {cells * args.replicates} fits", file=sys.stderr)
    print(f"  arms {arms}  overlap {overlap}  beta {beta}", file=sys.stderr)

    with tempfile.TemporaryDirectory() as tmp:
        cfg_path = build_config(arms, overlap, beta,
                                Path(tmp) / "simulation.yaml")
        run_study(study="design", out_dir=args.out,
                  simulation_config=cfg_path, priors=priors,
                  settings=StudySettings(replicates=args.replicates,
                                         draws=args.draws,
                                         tune=args.draws, chains=2),
                  overwrite=True,
                  progress=lambda m: print(f"  {m}", file=sys.stderr))

    frame = pd.read_parquet(Path(args.out) / "design.parquet")
    result = {
        "grid": {"arms": arms, "overlap": overlap, "beta": beta,
                 "replicates": args.replicates},
        "target_power": TARGET,
        "answers": smallest_sufficient(frame),
        "reading": (
            "This is a design calculation on synthetic deposits and is "
            "never an estimate of a real effect. It says what sampling "
            "would be needed to detect an effect of the stated size, not "
            "that an effect of that size exists."),
    }
    Path(args.out, "sufficient_design.json").write_text(
        json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
