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

# Section 3.6 rests entirely on this table, and Figure 5D plots it, but the
# pass never produced it: on a fresh clone the reporting stage would have found
# no draw_sensitivity.parquet and dropped the panel. It succeeded here only
# because an older run had left the file on disk. 24 fits of the Xiang model.
step "draw sensitivity - is the Xiang exclusion a result or a sampler artefact?"
# The grid is spelled out rather than left to the script's defaults: section
# 3.6 counts these fits out loud ("six seeds each, 24 fits"), so a drifting
# default must not be able to change the artifact underneath the prose.
"$PY" scripts/draw_sensitivity.py --dataset wuhan_shenzhen_megacities \
      --draws 250 500 1000 2000 \
      --seeds 20250101 20250202 20250303 20250404 20250505 20250606 \
      --cores 1 --overwrite >/dev/null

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

# --- leave-one-library-out model comparison, from the stored draws ---------
step "grouped cross-validation (section 3.8, Table 6)"
"$PY" scripts/grouped_cv.py >/dev/null

# --- the three published-as-strata deposits -------------------------------
# Transcription first: these write the processed stratum tables the analyses
# read. The first version of this script ran the analyses without them and
# succeeded only because the tables were already on disk from an earlier run --
# which is exactly the kind of hidden dependence this pass exists to expose.
step "strata deposits - transcribe, then analyse"
"$PY" scripts/transcribe_shandong_table1.py   >/dev/null
"$PY" scripts/transcribe_cambodia_table1.py   >/dev/null
"$PY" scripts/transcribe_madagascar_tables.py >/dev/null
"$PY" scripts/analyze_shandong.py   >/dev/null
"$PY" scripts/analyze_cambodia.py   >/dev/null
"$PY" scripts/analyze_madagascar.py >/dev/null

step "cross-deposit heterogeneity, and the two bounding analyses"
"$PY" scripts/analyze_heterogeneity.py   >/dev/null
"$PY" scripts/analyze_urban_rat_prior.py >/dev/null
"$PY" scripts/bound_guangdong.py         >/dev/null

# --- the simulation studies -----------------------------------------------
# The replicate and sampler settings are the ones in the published run
# records, passed explicitly. They are NOT the command defaults: recover was
# run at 40 replicates and 800/800, the default is 30 and 600/600. Relying on
# the default would have quietly replaced a published artifact with a
# differently configured one -- run_study's own guard caught this, and the
# settings are spelled out here so it cannot recur.
#
# `sieve simulate` is deliberately absent: it builds the synthetic smoke-test
# deposit under results/test/, which is software validation, not a published
# analysis artifact. So is find_rodent_candidates.py, which searches the
# literature over the network and so cannot be part of a deterministic pass;
# its output is a screening record, not an analysis result.
step "simulation - recovery study (40 replicates)"
sieve design recover --out-dir "../$RESULTS/simulation" \
     --replicates 40 --draws 800 --tune 800 --chains 2 --overwrite

step "simulation - the 864-fit design sweep (24 replicates, slow)"
sieve design design --out-dir "../$RESULTS/simulation" \
     --replicates 24 --draws 600 --tune 600 --chains 2 --overwrite

step "gate calibration - does passing a gate predict the estimator behaves?"
"$PY" scripts/calibrate_gates.py >/dev/null

step "cross-deposit report, figures, tables, legends"
sieve report --results-dir "$HE" \
  --compare "$XI" \
  --compare "../$RESULTS/shandong_vector_surveillance" \
  --compare "../$RESULTS/cambodia_rodent_interfaces" \
  --compare "../$RESULTS/madagascar_marojejy_landuse" \
  --out-dir "../$RESULTS/report"

# The per-deposit reports are a real product of the tool -- the strata deposits'
# figures are read straight out of theirs -- but the pass only ever rebuilt the
# combined one, so he2022's and Xiang's sat at whatever commit last touched them
# and showed up as stale in the provenance table below. Rebuild them too; it
# costs seconds.
step "per-deposit reports"
sieve report --results-dir "$HE" --out-dir "$HE/report"
sieve report --results-dir "$XI" --out-dir "$XI/report"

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
# A record with no environment block used to print as "older format", which
# reads like a harmless leftover. It is not: it means that step recorded no
# provenance at all, so the artifact beside it cannot say which code produced
# it. That is a defect in the step, and it is flagged as one.
ok = diff = none = 0
for f in sorted(pathlib.Path("$RESULTS").rglob("run_record*.json")):
    if "/test/" in str(f):
        continue
    try:
        e = json.load(open(f))["environment"]
    except (KeyError, ValueError):
        none += 1
        print(f"  NO-PROV  {f}  <- step records no provenance")
        continue
    good = e["git_commit"] == "$COMMIT" and not e["git_dirty"]
    ok, diff = (ok + 1, diff) if good else (ok, diff + 1)
    flag = "ok " if good else "DIFF"
    print(f"  {flag} {e['git_commit'][:8]} dirty={e['git_dirty']!s:5s} {f}")
print(f"\n  {ok} from this commit and clean, {diff} from elsewhere, {none} unattested")
if diff or none:
    print("  NOT a clean regeneration: see the flagged records above")
PYEOF
