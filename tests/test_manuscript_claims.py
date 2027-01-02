"""The manuscript's claims must match the repository and its artifacts.

Two defects motivated these tests, and both are replayed below so the checks
cannot quietly stop working:

* a sensitivity dimension declared in config that no code path reads, so the
  methods advertised an analysis the results did not contain; and
* a count in the prose that drifted from the artifacts when later revisions
  added fits.

The replay tests matter as much as the forward ones.  The disclosure check
passed its first forward test and still missed the defect it was written for,
because the phrase it looked for also occurs innocently in a figure legend.
Only injecting the defect exposed that.
"""

from __future__ import annotations

import re
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import verify_manuscript as vm  # noqa: E402


@pytest.fixture
def manuscript_text() -> str:
    return vm.manuscript_text()


@pytest.fixture
def swapped_manuscript(monkeypatch):
    """Point the checker at a mutated copy of the manuscript."""

    def _swap(text: str) -> None:
        tmp = Path(tempfile.mkstemp(suffix=".md")[1])
        tmp.write_text(text, encoding="utf-8")
        monkeypatch.setattr(vm, "MANUSCRIPT", tmp)

    return _swap


# --------------------------------------------------------------------------
# Forward: the repository as it stands is consistent.
# --------------------------------------------------------------------------

def test_every_declared_dimension_is_delivered_or_declared_dead():
    assert vm.check_declared_dimensions_are_delivered() == []


def test_unimplemented_dimensions_are_disclosed_in_the_manuscript():
    assert vm.check_unimplemented_dimensions_are_disclosed() == []


def test_prose_counts_trace_to_artifacts():
    if not vm.artifacts_available():  # pragma: no cover - results/ is untracked
        pytest.skip("results/ not built in this checkout")
    assert vm.check_prose_counts_trace_to_artifacts() == []


def test_registry_counts_match_the_manuscript():
    assert vm.check_registry_counts() == []


def test_the_prose_agrees_with_itself():
    assert vm.check_prose_is_internally_consistent() == []


def test_every_pinned_claim_is_still_parseable(manuscript_text):
    """A claim that stops matching must fail, never silently skip."""
    values, failures = vm._parse_prose_counts(manuscript_text)
    assert failures == []
    assert set(values) == set(vm._PROSE_CLAIMS)


# --------------------------------------------------------------------------
# Replay: each check still catches the defect it was written for.
# --------------------------------------------------------------------------

def test_a_stale_variant_count_is_caught(manuscript_text, swapped_manuscript):
    """The defect: section 3.9 said twenty-nine; the artifacts held more."""
    if not vm.artifacts_available():  # pragma: no cover
        pytest.skip("results/ not built in this checkout")
    stale = re.sub(r"Thirty-seven(\s+)variants", r"Twenty-nine\1variants",
                  manuscript_text)
    assert stale != manuscript_text, "the sentence this test injects into has moved"
    swapped_manuscript(stale)
    failures = vm.check_prose_counts_trace_to_artifacts()
    assert any("29" in f and "37" in f for f in failures), failures


def test_dead_config_is_caught(monkeypatch):
    """The defect: lineage_resolutions declared, never read, never disclosed."""
    monkeypatch.setattr(vm, "NOT_IMPLEMENTED", {})
    failures = vm.check_declared_dimensions_are_delivered()
    assert any("lineage_resolutions" in f for f in failures), failures


def test_a_stale_exemption_is_caught(monkeypatch):
    """An exemption for a key the code *does* read must fail too."""
    monkeypatch.setattr(
        vm, "NOT_IMPLEMENTED", {"prior_variants": "pretend this is dead"}
    )
    failures = vm.check_declared_dimensions_are_delivered()
    assert any("prior_variants" in f and "does read it" in f for f in failures), failures


def test_an_exemption_for_an_unknown_key_is_caught(monkeypatch):
    monkeypatch.setattr(vm, "NOT_IMPLEMENTED", {"no_such_dimension": "why"})
    failures = vm.check_declared_dimensions_are_delivered()
    assert any("stale" in f for f in failures), failures


def test_deleting_the_disclosure_is_caught(manuscript_text, swapped_manuscript):
    """Naming the dimension is not disclosure.

    'lineage resolution' also appears in the Figure 1D legend in its ordinary
    sense, so the check must look for the disclaimer, not just the phrase.
    """
    stripped = re.sub(
        r"\n+The configuration also declares three alternative lineage"
        r".*?resolution\.\n",
        "\n",
        manuscript_text,
        flags=re.S,
    )
    assert stripped != manuscript_text, "the disclosure paragraph has moved"
    assert "lineage resolution" in stripped.lower(), (
        "the innocent mention must survive, or this test proves nothing"
    )
    swapped_manuscript(stripped)
    failures = vm.check_unimplemented_dimensions_are_disclosed()
    assert any("lineage_resolutions" in f for f in failures), failures


def test_the_historical_defect_is_caught_without_any_artifacts(
    manuscript_text, swapped_manuscript
):
    """The defect that motivated these files, caught from the prose alone.

    Before the fix, section 3.9 said twenty-nine variants while the Figure 4A
    legend on the same page said thirty-five rows.  The two describe one set
    of fits, so the manuscript contradicted itself with no artifacts needed,
    which is what lets this check run in CI, where ``results/`` never exists.
    """
    broken = manuscript_text.replace("thirty-five were fitted", "twenty-nine were fitted")
    assert broken != manuscript_text, "the sentence this test injects into has moved"
    assert "35 rows over 5" in re.sub(r"\s+", " ", broken), (
        "the Figure 4A legend must keep its own count, or this test proves nothing"
    )
    swapped_manuscript(broken)

    failures = vm.check_prose_is_internally_consistent()
    assert any("Figure 4A legend says 35 rows" in f for f in failures), failures
    # It is caught twice over: the stated total no longer matches its parts.
    assert any("attempted=37" in f and "= 31" in f for f in failures), failures


def test_the_check_needs_no_results_tree(monkeypatch):
    """It must not quietly depend on artifacts; CI has none."""
    monkeypatch.setattr(vm, "_sensitivity_frames", list)
    monkeypatch.setattr(vm, "_figure4a", lambda: None)
    assert not vm.artifacts_available()
    assert vm.check_prose_is_internally_consistent() == []


def test_broken_registry_arithmetic_is_caught(manuscript_text, swapped_manuscript):
    broken = manuscript_text.replace(
        "Five reached a fitted model; twenty-four did not",
        "Five reached a fitted model; nineteen did not",
    )
    assert broken != manuscript_text, "the sentence this test injects into has moved"
    swapped_manuscript(broken)
    failures = vm.check_prose_is_internally_consistent()
    assert any("candidates_screened=29" in f for f in failures), failures


def test_rewording_a_pinned_claim_is_caught(manuscript_text, swapped_manuscript):
    """Editing the prose out of a pattern must fail loudly, not skip."""
    reworded = manuscript_text.replace(
        "variants were attempted across the five deposits",
        "variants were run across the five deposits",
    )
    assert reworded != manuscript_text, "the sentence this test injects into has moved"
    swapped_manuscript(reworded)
    failures = vm.check_prose_is_internally_consistent()
    assert any("no longer states" in f for f in failures), failures


def test_a_wrong_registry_count_is_caught(manuscript_text, swapped_manuscript):
    wrong = re.sub(r"Twenty-nine(\s+)candidates were screened",
                   r"Twenty-four\1candidates were screened", manuscript_text)
    assert wrong != manuscript_text, "the sentence this test injects into has moved"
    swapped_manuscript(wrong)
    failures = vm.check_registry_counts()
    assert any("24" in f for f in failures), failures


# --------------------------------------------------------------------------
# The generative AI commit count.
#
# This is the one claim in the manuscript that goes stale without anyone
# touching the prose, so it gets the same defect-injection treatment as the
# rest: a forward test that it passes today proves very little on its own.
# --------------------------------------------------------------------------


def test_the_ai_commit_count_is_true_of_this_repository():
    assert vm.history_available(), "the working checkout should not be shallow"
    assert vm.check_ai_commit_count() == []


def test_the_count_is_a_floor_below_the_real_number():
    """The claim is 'more than N': N must be under the true count, never equal."""
    actual = vm.ai_commit_count()
    assert actual > 0, "no commits credit an AI assistant; the claim is wrong"
    assert vm.expected_floor(actual) < actual


@pytest.mark.parametrize(
    ("count", "floor"),
    [(1, 0), (10, 0), (11, 10), (90, 80), (91, 90), (99, 90), (100, 90), (101, 100)],
)
def test_the_floor_never_equals_or_exceeds_the_count(count, floor):
    assert vm.expected_floor(count) == floor
    assert vm.expected_floor(count) < count


@pytest.mark.parametrize(
    "word", ["ninety", "ninety-two", "forty", "one hundred", "two hundred thirty"]
)
def test_the_words_the_check_emits_can_be_read_back(word):
    assert vm._in_words(vm._as_int(word)) == word


def _reword_commit_count(text: str, replacement: str) -> str:
    """Swap whatever floor the statement currently gives for `replacement`.

    These two tests used to hardcode the floor, so every time the repository
    crossed one they failed for a reason that had nothing to do with what
    they check. The phrase is found rather than assumed; a statement that has
    genuinely moved still fails loudly, because the pattern then matches
    nothing.
    """
    reworded, n = re.subn(
        r"more than [a-z ]+ commits", f"more than {replacement} commits", text
    )
    assert n == 1, "the AI statement's wording has moved"
    return reworded


def test_an_inflated_count_is_caught(manuscript_text, swapped_manuscript):
    """A claim above the true count is false, not merely stale."""
    swapped_manuscript(_reword_commit_count(manuscript_text, "nine hundred"))
    failures = vm.check_ai_commit_count()
    assert any("false" in f for f in failures), failures


def test_a_stale_count_is_caught(manuscript_text, swapped_manuscript):
    """A floor left behind by a decade of new commits is reported as stale."""
    swapped_manuscript(_reword_commit_count(manuscript_text, "ten"))
    failures = vm.check_ai_commit_count()
    assert any("stale" in f for f in failures), failures


def test_deleting_the_ai_disclosure_is_caught(manuscript_text, swapped_manuscript):
    """Dropping the statement must fail loudly rather than vacuously pass."""
    stripped = re.split(r"#*\s*10 Generative AI statement",
                        manuscript_text)[0]
    assert stripped != manuscript_text, "the AI statement's heading has moved"
    swapped_manuscript(stripped)
    failures = vm.check_ai_commit_count()
    assert any("no longer claims a commit count" in f for f in failures), failures


def test_a_shallow_clone_skips_rather_than_lies(monkeypatch):
    """In a shallow clone the count is a fiction, so the check must not run."""
    monkeypatch.setattr(vm, "_git", lambda *a: "true\n" if a[:2] == ("rev-parse", "--is-shallow-repository") else "")
    assert vm.history_available() is False


# ---------------------------------------------------------------------------
# No results document may claim its posteriors were overridden past a gate
# unless the gate artifacts record a stop.
#
# This drifted twice. Recalibration turned G4 and G5 from critical gates into
# warnings; Figure 1's captions kept asserting a stop (fixed in figures.py,
# guarded in test_figures.py) and RESULTS_DRAFT.md kept asserting one for
# longer still, because nothing in this suite read that file. MANUSCRIPT.md is
# exempt: it is banner-marked SUPERSEDED and deliberately preserves the old
# wording as the record of what changed.

# The submission manuscript is a Word file: the Markdown it was built
# from has been removed, so this guard reads the document a reviewer
# receives. The draft beside it is still Markdown.
_RESULT_DOCS = ("docs/archive/RESULTS_DRAFT.md", "docs/FRONTIERS_MANUSCRIPT.docx")

# Phrases that assert an override happened. A document may mention the flag --
# naming it, or denying it was used -- without claiming to have used it, so
# match the claim rather than the flag.
_OVERRIDE_CLAIMS = (
    re.compile(r"stopped by a critical (?:quality |QC )?gate", re.I),
    re.compile(r"(?:was|were|produced) .{0,40}under --despite-gates", re.I),
    re.compile(r"fitted under --despite-gates", re.I),
    re.compile(r"\bSTOP\b \((?:G\d)\)"),
)

# A claim can straddle a line break, and markdown emphasis can sit inside it:
# the first version of this guard scanned line by line against the raw text
# and so missed both "stopped by\na critical QC gate" and "**STOP** (G5)".
# Normalize first, keeping an offset -> line map so failures still cite a line.
_MARKUP = re.compile(r"[*`_]+")


def _normalized(text: str) -> tuple[str, list[int]]:
    """The document as one whitespace-collapsed line, plus a line number per
    character, so a match can be reported where the author will find it."""
    out: list[str] = []
    lines: list[int] = []
    pending_space = False
    for line_no, line in enumerate(text.splitlines(), start=1):
        for ch in _MARKUP.sub("", line):
            if ch.isspace():
                pending_space = True
                continue
            if pending_space and out:
                out.append(" ")
                lines.append(line_no)
            pending_space = False
            out.append(ch)
            lines.append(line_no)
        pending_space = True
    return "".join(out), lines


def _gated_deposits(root: Path | None = None) -> tuple[list[str], list[str]]:
    """The real deposits that faced the gates, and those among them that failed.

    Synthetic runs are excluded. The fixture under ``results/test`` passes all
    seven gates today, so scanning it changed nothing -- but a fixture written
    later to exercise a FAILING gate would have been read as evidence that a
    real stop occurred, and would have switched this guard off for the real
    documents without anyone noticing. A synthetic deposit is evidence about
    the pipeline, never about the analysis the documents describe.
    """
    import json

    from sieve.reporting.artifacts import ArtifactStore

    root = root or Path(__file__).resolve().parents[1] / "results"
    real, blocked = [], []
    for path in sorted(root.glob("*/qc/qc_gates.json")) if root.exists() else []:
        deposit = path.parts[-3]
        if ArtifactStore(str(path.parents[1])).is_synthetic():
            continue
        real.append(deposit)
        qc = json.loads(path.read_text(encoding="utf-8"))
        if any(g["status"] == "fail" for g in (qc.get("gates") or [])):
            blocked.append(deposit)
    return real, blocked


def _override_claims_in(text: str) -> list[str]:
    flat, lines = _normalized(text)
    found = []
    for pattern in _OVERRIDE_CLAIMS:
        for m in pattern.finditer(flat):
            # A denial is not a claim: "No fit reported here was produced
            # with --despite-gates" must not trip the guard.
            window = flat[max(0, m.start() - 60):m.start()]
            if re.search(r"\b(no|neither|never|not)\b[^.]*$", window, re.I):
                continue
            found.append(f"line {lines[m.start()]}: {m.group(0)!r}")
    return sorted(set(found))


@pytest.mark.parametrize("doc", _RESULT_DOCS)
def test_no_results_document_claims_an_override_that_did_not_happen(doc):
    root = Path(__file__).resolve().parents[1]
    path = root / doc
    if not path.exists():
        pytest.skip(f"{doc} is not in this checkout")
    real, blocked = _gated_deposits()
    if not real:
        # Either no artifacts, or only synthetic ones. Nothing is known about
        # what the real gates did, so there is nothing to hold the prose to.
        pytest.skip("no real gated deposit in this checkout")
    if blocked:
        return  # A stop really happened; the documents may say so.
    from sieve.docx_text import read_docx_text

    text = (read_docx_text(path) if path.suffix == ".docx"
            else path.read_text(encoding="utf-8"))
    offenders = _override_claims_in(text)
    assert not offenders, (
        f"no deposit has a failing gate, but {doc} still claims the analysis "
        f"was overridden past one: {offenders}")


def test_the_override_guard_catches_the_defect_it_was_written_for():
    """Every stale assertion RESULTS_DRAFT.md carried until 2026-12-27."""
    stale = (
        "**Status: not a releasable result set.** Both analysed deposits "
        "are stopped by\na critical QC gate, and every fit reported here was "
        "produced with\n`--despite-gates`.\n\n"
        "| QC verdict | **STOP** (G5) | **STOP** (G4) |\n\n"
        "Every posterior in this document was therefore fitted under "
        "`--despite-gates`.\n"
    )
    found = _override_claims_in(stale)
    # The line-spanning phrase, the emphasised table verdict, and the flag.
    assert any("stopped by a critical QC gate" in f for f in found), found
    assert any("STOP (G5)" in f for f in found), found
    assert any("despite-gates" in f for f in found), found


def test_the_override_guard_allows_a_denial():
    """Saying the override did NOT happen must not trip the guard."""
    fixed = ("No fit reported here was produced with `--despite-gates`; each "
             "was fitted with its warnings recorded. On each deposit's "
             "declared contrast every shortfall is informational, so none "
             "stops the primary model.")
    assert _override_claims_in(fixed) == []


def _write_deposit(root: Path, name: str, *, status: str, synthetic: bool) -> None:
    import json
    qc = root / name / "qc"
    qc.mkdir(parents=True, exist_ok=True)
    doc = {"primary_model_allowed": status != "fail",
           "gates": [{"gate_id": "G5", "status": status, "critical": True,
                      "margins": []}]}
    if synthetic:
        doc["synthetic"] = True
    (qc / "qc_gates.json").write_text(json.dumps(doc), encoding="utf-8")


def test_a_synthetic_fixture_cannot_switch_the_override_guard_off(tmp_path):
    """The hardening this function exists for.

    A synthetic deposit whose gate FAILS used to count as evidence that a
    real stop happened, which would have let every override claim through
    unchecked. It must be ignored instead.
    """
    _write_deposit(tmp_path, "real_one", status="warn", synthetic=False)
    _write_deposit(tmp_path, "fixture", status="fail", synthetic=True)
    real, blocked = _gated_deposits(tmp_path)
    assert real == ["real_one"]
    assert blocked == []


def test_a_real_failing_deposit_still_permits_the_claim(tmp_path):
    """The other direction: a genuine stop must not be suppressed."""
    _write_deposit(tmp_path, "real_one", status="fail", synthetic=False)
    real, blocked = _gated_deposits(tmp_path)
    assert real == ["real_one"]
    assert blocked == ["real_one"]


def test_only_synthetic_deposits_means_nothing_is_known(tmp_path):
    _write_deposit(tmp_path, "fixture", status="fail", synthetic=True)
    assert _gated_deposits(tmp_path) == ([], [])


# --------------------------------------------------------------------------
# The design sweep: the artifact must implement the config it claims to, and
# the prose must quote the artifact. This project has twice published power
# figures that had drifted from the sweep behind them, once by re-running the
# sweep without re-deriving the prose and once by running it under a
# configuration the repository did not declare, so both directions are held.
# --------------------------------------------------------------------------

def _needs_sweep():
    if not vm.design_sweep_available():  # pragma: no cover - results/ untracked
        pytest.skip("results/simulation not built in this checkout")


def test_the_sweep_on_disk_implements_the_declared_config():
    _needs_sweep()
    failures = [f for f in vm.check_sweep_matches_declared_config()
                if "provenance" not in f]
    assert failures == [], failures


def test_the_power_figures_in_the_prose_are_the_ones_in_the_sweep():
    _needs_sweep()
    assert vm.check_power_figures_trace_to_the_sweep() == []


def test_a_sweep_run_under_the_wrong_config_is_caught(monkeypatch):
    """The defect: the sweep held 49 lineages; the config declared 25."""
    _needs_sweep()
    import json

    record = json.loads(vm.DESIGN_RECORD.read_text(encoding="utf-8"))
    record["config"]["design"]["base"]["n_lineages"] = 49
    tmp = Path(tempfile.mkstemp(suffix=".json")[1])
    tmp.write_text(json.dumps(record), encoding="utf-8")
    monkeypatch.setattr(vm, "DESIGN_RECORD", tmp)

    failures = vm.check_sweep_matches_declared_config()
    assert any("n_lineages" in f or "base" in f for f in failures), failures


def test_a_stale_power_figure_is_caught(manuscript_text, swapped_manuscript):
    """The defect: section 2.5 quoted the previous sweep's percentages."""
    _needs_sweep()
    stale = manuscript_text.replace(
        "exclude zero in 25.0% of replicates", "exclude zero in 62.5% of replicates")
    assert stale != manuscript_text, "the sentence this test injects into has moved"
    swapped_manuscript(stale)
    failures = vm.check_power_figures_trace_to_the_sweep()
    assert any("62.5" in f for f in failures), failures


def test_rewording_the_power_sentence_fails_loudly(manuscript_text, swapped_manuscript):
    """A silent skip would be worse than a failure: the check must say so."""
    _needs_sweep()
    reworded = manuscript_text.replace("the three overlap bands run", "the bands are")
    assert reworded != manuscript_text, "the sentence this test injects into has moved"
    swapped_manuscript(reworded)
    failures = vm.check_power_figures_trace_to_the_sweep()
    assert any("no longer matches the pattern" in f for f in failures), failures
