#!/usr/bin/env bash
# Regenerate every published analysis artifact in one pass, in order.
#
# Outstanding item 9: thirteen of the fifteen published artifacts were written
# from a working tree holding uncommitted changes, at six different commits.
# The numbers were reproducible -- one environment, pinned -- but no single
# commit produced the whole set. This script is what makes that possible: run
# it from a clean tree at a tag, and every run record carries that tag's commit
# with git_dirty false.
#
#   ./scripts/regenerate_all.sh            # into results/
#   RESULTS=results.new ./scripts/regenerate_all.sh
#
# It refuses to start from a dirty tree, because a run that cannot say which
# commit produced it is the defect this script exists to remove.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

PY="${PY:-/opt/anaconda3/envs/sieve/bin/python}"
RESULTS="${RESULTS:-results}"
FORCE_DIRTY="${FORCE_DIRTY:-0}"

if [ -n "$(git status --porcelain)" ] && [ "$FORCE_DIRTY" != "1" ]; then
  echo "refusing to run: the working tree is dirty." >&2
  echo "The point of this pass is that one commit produces the whole set." >&2
  echo "Commit or stash first, or set FORCE_DIRTY=1 to override knowingly." >&2
  exit 1
fi

COMMIT="$(git rev-parse HEAD)"
DESCRIBE="$(git describe --tags --always --dirty)"
echo "regenerating from $DESCRIBE ($COMMIT) into $RESULTS/"
echo

step() { echo; echo "=== $* ==="; }
sieve() { ( cd "$ROOT/scripts" && PYTHONPATH=. "$PY" -m sieve.cli "$@" >/dev/null ); }

HE="../$RESULTS/he2022_game_animals"
XI="../$RESULTS/wuhan_shenzhen_megacities"

# --- the two library-level deposits, each through the full ladder ----------
step "He 2022 - harmonize, qc, matrix"
sieve build-he    ../data/external/he2022_game_animals --out "$HE/processed"
sieve qc     --dataset he2022_game_animals --processed-dir "$HE/processed" --out-dir "$HE/qc"
sieve matrix --dataset he2022_game_animals --processed-dir "$HE/processed" \
             --out-dir "$HE/matrix" --resolution lineage

step "Xiang 2026 - harmonize, qc, matrix"
sieve build-xiang ../data/external/wuhan_shenzhen_megacities --out "$XI/processed"
sieve qc     --dataset wuhan_shenzhen_megacities --processed-dir "$XI/processed" --out-dir "$XI/qc"
sieve matrix --dataset wuhan_shenzhen_megacities --processed-dir "$XI/processed" \
             --out-dir "$XI/matrix" --resolution lineage

# Single-core: the sampler's seed reproduces only when the chains are drawn
# the same way, and this is the long pole -- roughly 38 minutes for He.
step "He 2022 - bayesian (the long one)"
sieve bayesian --frame "$HE/matrix/analysis_frame_lineage.parquet" \
               --processed-dir "$HE/processed" --out-dir "$HE/bayesian" --cores 1

step "Xiang 2026 - bayesian"
sieve bayesian --frame "$XI/matrix/analysis_frame_lineage.parquet" \
               --processed-dir "$XI/processed" --out-dir "$XI/bayesian" --cores 1

step "connectivity"
sieve connectivity --frame "$HE/matrix/analysis_frame_lineage.parquet" \
                   --posterior-dir "$HE/bayesian" --out-dir "$HE/connectivity" --model M3
sieve connectivity --frame "$XI/matrix/analysis_frame_lineage.parquet" \
                   --posterior-dir "$XI/bayesian" --out-dir "$XI/connectivity" --model M3

step "validation (leave-one-library-out)"
sieve validate --frame "$HE/matrix/analysis_frame_lineage.parquet" \
               --posterior-dir "$HE/bayesian" --out-dir "$HE/validation" --model M3 --cores 1
sieve validate --frame "$XI/matrix/analysis_frame_lineage.parquet" \
               --posterior-dir "$XI/bayesian" --out-dir "$XI/validation" --model M3 --cores 1

# --- the three published-as-strata deposits -------------------------------
step "strata deposits"
"$PY" scripts/analyze_shandong.py   >/dev/null
"$PY" scripts/analyze_cambodia.py   >/dev/null
"$PY" scripts/analyze_madagascar.py >/dev/null

# --- the design sweep -----------------------------------------------------
# `sieve simulate` is deliberately not here: it builds the synthetic smoke-test
# deposit under results/test/, which is software validation, not a published
# analysis artifact.
step "simulation (recovery, then the 864-fit design sweep -- slow)"
sieve design recover --out-dir "../$RESULTS/simulation"
sieve design design  --out-dir "../$RESULTS/simulation" --overwrite

# --- everything downstream of the fits ------------------------------------
step "cross-deposit report, figures, tables, legends"
sieve report --results-dir "$HE" \
  --compare "$XI" \
  --compare "../$RESULTS/shandong_vector_surveillance" \
  --compare "../$RESULTS/cambodia_rodent_interfaces" \
  --compare "../$RESULTS/madagascar_marojejy_landuse" \
  --out-dir "../$RESULTS/report"

step "standalone figures, manuscript sync, calculator"
"$PY" scripts/figure_shandong.py        >/dev/null
"$PY" scripts/figure_simulation.py      >/dev/null
"$PY" scripts/sync_manuscript_figures.py
"$PY" scripts/make_design_calculator.py

step "verify the manuscript still matches its artifacts"
"$PY" scripts/verify_manuscript.py

echo
echo "done. every run record below should carry $COMMIT with git_dirty false:"
"$PY" - <<PYEOF
import json, pathlib
for f in sorted(pathlib.Path("$RESULTS").rglob("run_record*.json")):
    if "/test/" in str(f):
        continue
    try:
        e = json.load(open(f))["environment"]
    except (KeyError, ValueError):
        print(f"  {f}: no environment block (older format)")
        continue
    flag = "ok " if (e["git_commit"] == "$COMMIT" and not e["git_dirty"]) else "DIFF"
    print(f"  {flag} {e['git_commit'][:8]} dirty={e['git_dirty']!s:5s} {f}")
PYEOF
