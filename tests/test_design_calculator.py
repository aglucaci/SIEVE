"""The design calculator reports the sweep, and refuses to flatter it."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from sieve.design import DESIGN_GRID, assess_design, summarise_sweep
from sieve.design.calculator import _wilson, load_sweep

SWEEP = Path(__file__).resolve().parents[1] / "results/simulation/design.parquet"
needs_sweep = pytest.mark.skipif(not SWEEP.exists(), reason="no design sweep")


@pytest.fixture(scope="module")
def sweep() -> pd.DataFrame:
    return load_sweep(SWEEP)


@needs_sweep
def test_every_grid_cell_is_populated(sweep):
    rows = summarise_sweep(sweep)
    assert len(rows) == 4 * 3 * 3
    assert all(r["replicates"] == 24 for r in rows)


@needs_sweep
def test_more_overlap_never_hurts_recovery_at_a_real_effect(sweep):
    """The gate exists because overlap predicts recovery. Check it still does."""
    low = assess_design(120, 0.29, 0.70, sweep=sweep)["recovery"]["excludes_zero"]
    high = assess_design(120, 0.80, 0.70, sweep=sweep)["recovery"]["excludes_zero"]
    assert high >= low


@needs_sweep
def test_the_g5_floor_is_what_the_sweep_says_it_is(sweep):
    """0.29 target lands below the 0.30 floor; 0.50 and 0.80 clear it."""
    assert not assess_design(60, 0.29, 0.35, sweep=sweep)["gates"]["G5_host_overlap_passes"]
    assert assess_design(60, 0.80, 0.35, sweep=sweep)["gates"]["G5_host_overlap_passes"]


@needs_sweep
def test_an_off_grid_request_says_so_rather_than_interpolating(sweep):
    r = assess_design(45, 0.6, 0.5, sweep=sweep)
    assert r["exact_grid_point"] is False
    assert r["evaluated_at"] != r["requested"]
    assert any("nearest cell" in c for c in r["caveats"])


@needs_sweep
def test_a_null_design_is_not_reported_as_power(sweep):
    r = assess_design(120, 0.80, 0.0, sweep=sweep)
    assert any("false-positive rate, not power" in c for c in r["caveats"])


@needs_sweep
def test_every_answer_carries_the_synthetic_caveat(sweep):
    for r in summarise_sweep(sweep):
        assert any("not a guarantee on real data" in c for c in r["caveats"])


@needs_sweep
def test_the_interval_is_always_reported_and_contains_the_point(sweep):
    for r in summarise_sweep(sweep):
        lo, hi = r["recovery"]["excludes_zero_ci95"]
        assert lo <= r["recovery"]["excludes_zero"] <= hi


def test_a_missing_sweep_refuses_rather_than_inventing(tmp_path):
    with pytest.raises(FileNotFoundError, match="has no model to fall back on"):
        load_sweep(tmp_path / "absent.parquet")


@pytest.mark.parametrize("k,n", [(0, 24), (24, 24), (12, 24), (1, 24)])
def test_the_interval_stays_inside_zero_and_one(k, n):
    lo, hi = _wilson(k, n)
    assert 0.0 <= lo <= hi <= 1.0


def test_the_grid_is_declared_for_callers():
    assert DESIGN_GRID["libraries_per_arm"] == (15, 30, 60, 120)
