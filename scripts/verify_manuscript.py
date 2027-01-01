"""Check that the manuscript's claims match the repository and its artifacts.

Two classes of defect motivated this script, both found by reading rather
than by running the pipeline, and neither visible to the existing checks:

1. The methods declared a sensitivity dimension (``lineage_resolutions``)
   that no code path reads, so the manuscript advertised an analysis the
   results did not contain.  ``check_declared_dimensions_are_delivered``
   is a static check: it needs no ``results/`` tree and fails the moment
   dead configuration is added.

2. A count in the prose ("twenty-nine variants were fitted") drifted away
   from the artifacts when later revisions added variants.  The existing
   verification recomputed numbers that appear *in* artifacts; it could
   not catch a prose number with no artifact behind it.
   ``check_prose_counts_trace_to_artifacts`` pins the counts that describe
   the analysis as a whole.

That second defect was also visible without any artifacts at all: section
2.9 said twenty-nine variants while the Figure 4A legend on the same page
said thirty-five rows, and the two describe one set of fits.
``check_prose_is_internally_consistent`` asks only whether the manuscript
agrees with itself, so unlike the artifact checks it runs anywhere, in CI,
where ``results/`` is gitignored and only a synthetic tree is ever built,
it is the one of the three that can still catch a drifted count.

Run standalone::

    python scripts/verify_manuscript.py

Exit status is 0 when every check passes, 1 otherwise.  ``tests/
test_manuscript_claims.py`` runs the same functions under pytest.
"""

from __future__ import annotations

import glob
import json
import re
import subprocess
from pathlib import Path

import pandas as pd
import yaml

from sieve.docx_text import read_docx_text

ROOT = Path(__file__).resolve().parents[1]
#: The submission document itself. The Markdown it was built from has
#: been removed from the repository, so every check below reads the Word
#: file -- the artifact a reviewer actually receives. ``read_docx_text``
#: needs only the standard library, so this still runs in CI.
MANUSCRIPT = ROOT / "docs" / "FRONTIERS_MANUSCRIPT.docx"
SUPPLEMENT = ROOT / "docs" / "SUPPLEMENTARY.docx"


def manuscript_text() -> str:
    """The manuscript's prose, read from whichever form MANUSCRIPT names.

    Normally that is the Word file, which is unzipped. The replay tests in
    tests/test_manuscript_claims.py point MANUSCRIPT at a temporary Markdown
    file holding a deliberately corrupted copy of the same prose, to prove
    each check still catches the defect it was written for; reading by
    suffix lets them keep doing that without building a .docx per injection.
    """
    if MANUSCRIPT.suffix == ".docx":
        return read_docx_text(MANUSCRIPT)
    return MANUSCRIPT.read_text(encoding="utf-8")
def submission_text() -> str:
    """The manuscript's prose plus the supplement's.

    Some claims this file checks are made in the supplementary notes rather
    than in the article, because detail was moved there to meet the 12,000
    word limit. A check anchored on the manuscript alone would have started
    reporting that the prose "no longer matches the pattern this check
    reads" the moment a passage moved, which is indistinguishable from the
    prose being wrong. The submission is both documents, so checks on prose
    that may live in either read both. Nothing is duplicated between them:
    passages were moved, not copied, so a pattern still matches once.
    """
    if not SUPPLEMENT.exists():
        return manuscript_text()
    return manuscript_text() + "\n" + read_docx_text(SUPPLEMENT)


SOURCE_DIR = ROOT / "scripts" / "sieve"

# Config mappings whose keys each declare an analysis dimension.  A key here
# is a promise that the pipeline does something; this file checks the promise
# is kept.  Extend the tuple as new declarative blocks are added.
DECLARED_DIMENSION_BLOCKS: tuple[tuple[str, str], ...] = (
    ("model_comparisons", "sensitivity"),
)

# Dimensions knowingly declared but not implemented.  The reason is required,
# and the manuscript must say so too.  The check is two-way: a key listed
# here that the code *does* read is a stale exemption and also fails.
NOT_IMPLEMENTED: dict[str, str] = {
    "lineage_resolutions": (
        "Declared for a planned resolution sweep that was never fitted. "
        "No code path reads the key; section 2.9 of the manuscript states "
        "that these variants were not fitted."
    ),
}

NUMBER_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
    "nineteen": 19, "twenty": 20, "twenty-one": 21, "twenty-two": 22,
    "twenty-three": 23, "twenty-four": 24, "twenty-five": 25,
    "twenty-six": 26, "twenty-seven": 27, "twenty-eight": 28,
    "twenty-nine": 29, "thirty": 30, "thirty-one": 31, "thirty-two": 32,
    "thirty-three": 33, "thirty-four": 34, "thirty-five": 35,
    "thirty-six": 36, "thirty-seven": 37, "thirty-eight": 38,
    "thirty-nine": 39, "forty": 40,
}


_TENS = {
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
    "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
}


def _as_int(token: str) -> int:
    """Read '37' or 'thirty-seven' as 37."""
    token = token.strip().lower().replace(",", "")
    if token.isdigit():
        return int(token)
    if token in NUMBER_WORDS:
        return NUMBER_WORDS[token]
    # Compounds the explicit table does not enumerate: "ninety-two",
    # "one hundred", "two hundred thirty". The table stays authoritative for
    # everything it does list, so existing callers are unaffected.
    if "-" in token:
        tens, _, units = token.partition("-")
        if tens in _TENS and NUMBER_WORDS.get(units, 99) < 10:
            return _TENS[tens] + NUMBER_WORDS[units]
    if token in _TENS:
        return _TENS[token]
    head, sep, rest = token.partition(" hundred")
    if sep and head in NUMBER_WORDS and NUMBER_WORDS[head] < 10:
        rest = rest.replace(" and ", " ").strip()
        return NUMBER_WORDS[head] * 100 + (_as_int(rest) if rest else 0)
    raise AssertionError(f"cannot read {token!r} as a number")


def _source_text() -> str:
    return "\n".join(
        p.read_text(encoding="utf-8")
        for p in sorted(SOURCE_DIR.rglob("*.py"))
    )


def _load_block(config_name: str, block: str) -> dict:
    data = yaml.safe_load((ROOT / "config" / f"{config_name}.yaml").read_text())
    node = data.get(block)
    assert isinstance(node, dict), (
        f"config/{config_name}.yaml has no mapping at {block!r}; "
        "DECLARED_DIMENSION_BLOCKS is out of date"
    )
    return node


# --------------------------------------------------------------------------
# Check 1: every declared analysis dimension is delivered, or declared dead.
# --------------------------------------------------------------------------

def check_declared_dimensions_are_delivered() -> list[str]:
    """Each key of a declarative config block must be read by the code.

    Needs no ``results/`` tree, so it runs in any checkout.
    """
    failures: list[str] = []
    source = _source_text()
    seen: set[str] = set()

    for config_name, block in DECLARED_DIMENSION_BLOCKS:
        for key in _load_block(config_name, block):
            seen.add(key)
            is_read = f'"{key}"' in source or f"'{key}'" in source
            exempt = key in NOT_IMPLEMENTED
            if exempt and is_read:
                failures.append(
                    f"{config_name}.{block}.{key} is listed in NOT_IMPLEMENTED "
                    "but the code does read it; remove the exemption"
                )
            elif not exempt and not is_read:
                failures.append(
                    f"{config_name}.{block}.{key} is declared in config but no "
                    f"code under {SOURCE_DIR.relative_to(ROOT)} reads it. Either "
                    "implement it, delete it, or add it to NOT_IMPLEMENTED with "
                    "a reason and say so in the manuscript."
                )

    stale = set(NOT_IMPLEMENTED) - seen
    if stale:
        failures.append(
            f"NOT_IMPLEMENTED names {sorted(stale)}, which no declarative "
            "config block declares; the exemption is stale"
        )
    return failures


# Wording that disclaims a dimension, rather than merely naming it.
_DISCLAIMERS = ("not fitted", "never fitted", "were not run", "not run")
_DISCLOSURE_WINDOW = 400


def check_unimplemented_dimensions_are_disclosed() -> list[str]:
    """Anything in NOT_IMPLEMENTED must be *disclaimed* in the manuscript.

    Naming the dimension is not enough.  "lineage resolution" also occurs in
    a figure legend in its ordinary sense, so a bare substring test passes
    even with the disclosure deleted, which is how this check first failed
    its own replay.  Require the phrase and a disclaimer close together.
    """
    if not MANUSCRIPT.exists():  # pragma: no cover
        return [f"{MANUSCRIPT} is missing"]
    text = re.sub(r"\s+", " ", manuscript_text()).lower()
    failures = []
    for key in NOT_IMPLEMENTED:
        # The manuscript names the dimension in prose, not by its config key.
        prose = key.replace("_", " ").rstrip("s")
        disclosed = any(
            any(
                d in text[m.start(): m.start() + _DISCLOSURE_WINDOW]
                for d in _DISCLAIMERS
            )
            for m in re.finditer(re.escape(prose), text)
        )
        if not disclosed:
            failures.append(
                f"{key} is declared-but-not-implemented, and the manuscript "
                f"never says so: no {_DISCLAIMERS} within "
                f"{_DISCLOSURE_WINDOW} characters of {prose!r}. An "
                "undisclosed gap between what the methods promise and what ran."
            )
    return failures


# --------------------------------------------------------------------------
# Check 2: the prose agrees with itself.
# --------------------------------------------------------------------------

# What the manuscript states about its own analysis.  The first group of each
# pattern is a count, written as a word or as digits.  Both the artifact check
# and the internal-consistency check read §2.9 through this one table, so they
# cannot drift apart.
_PROSE_CLAIMS: dict[str, str] = {
    "attempted": r"([A-Za-z\-]+|\d+) variants were attempted",
    "fitted": (
        r"variants were attempted across the five deposits: "
        r"([A-Za-z\-]+|\d+) were fitted"
    ),
    # The separator is open: the manuscript once wrote this apposition
    # with an em dash and now writes it as a parenthesis, and either is
    # the same claim. Only the count is pinned.
    "not_estimable": r"were fitted and ([A-Za-z\-]+|\d+)\s*[\u2014\-(,:]\s*no-pools",
    "figure4a_rows": r"(\d+) rows over \d+\s*deposits",
    "figure4a_deposits": r"\d+ rows over (\d+)\s*deposits",
    "candidates_screened": r"([A-Za-z\-]+) candidates were screened",
    "deposits_fitted": r"([A-Za-z\-]+) reached a fitted model",
    "candidates_unfitted": r"reached a fitted model; ([a-z\-]+) did not",
}


def _parse_prose_counts(text: str) -> tuple[dict[str, int], list[str]]:
    """Read the counts the manuscript states about itself.

    Returns the values it could read and a failure for each it could not.
    A claim that stops matching is a failure, not a silent skip: the prose
    and this table are meant to be edited together.
    """
    flat = re.sub(r"\s+", " ", text)
    values: dict[str, int] = {}
    failures: list[str] = []
    for key, pattern in _PROSE_CLAIMS.items():
        match = re.search(pattern, flat)
        if match is None:
            failures.append(
                f"the manuscript no longer states {key!r} in the form this "
                f"check reads (pattern {pattern!r}); the prose and "
                "_PROSE_CLAIMS are meant to be edited together"
            )
            continue
        values[key] = _as_int(match.group(1))
    return values, failures


def check_prose_is_internally_consistent() -> list[str]:
    """The manuscript's own numbers must add up, with no artifacts needed.

    This is the check that would have caught the defect these files exist
    for.  Before the fix, section 2.9 said twenty-nine variants while the
    Figure 4A legend in the same file said thirty-five rows: the two describe
    the same set, so the manuscript contradicted itself on its own page.  No
    ``results/`` tree is required to see that, which is why this check runs
    everywhere, CI included, where the artifact checks cannot.
    """
    if not MANUSCRIPT.exists():  # pragma: no cover
        return [f"{MANUSCRIPT} is missing"]
    values, failures = _parse_prose_counts(manuscript_text())

    def compare(left: str, right: tuple[str, ...], why: str) -> None:
        """Fail when a stated total disagrees with the parts it is made of."""
        if left not in values or any(k not in values for k in right):
            return  # the parse failure above already says so
        total, parts = values[left], [values[k] for k in right]
        if total != sum(parts):
            joined = " + ".join(f"{k}={v}" for k, v in zip(right, parts))
            failures.append(
                f"the manuscript contradicts itself: {left}={total} but "
                f"{joined} = {sum(parts)}. {why}"
            )

    compare(
        "attempted", ("fitted", "not_estimable"),
        "Section 2.9 states a total and its two parts; they must agree.",
    )
    compare(
        "candidates_screened", ("deposits_fitted", "candidates_unfitted"),
        "Section 2.1 splits the registry into the deposits that reached a "
        "model and those that did not.",
    )

    # The assertion that matters most: section 2.9's fitted count and the
    # Figure 4A legend's row count describe the same set of fits, and these
    # two are exactly what drifted apart before.
    if "fitted" in values and "figure4a_rows" in values:
        if values["fitted"] != values["figure4a_rows"]:
            failures.append(
                f"section 2.9 says {values['fitted']} variants were fitted but "
                f"the Figure 4A legend says {values['figure4a_rows']} rows; the "
                "two describe the same set of fits. This is the disagreement "
                "that stood in the submitted draft (twenty-nine against 35)."
            )

    if "deposits_fitted" in values and "figure4a_deposits" in values:
        if values["deposits_fitted"] != values["figure4a_deposits"]:
            failures.append(
                f"section 2.1 says {values['deposits_fitted']} deposits reached "
                f"a model but the Figure 4A legend groups "
                f"{values['figure4a_deposits']}"
            )
    return failures


# --------------------------------------------------------------------------
# Check 3: counts in the prose trace to artifacts on disk.
# --------------------------------------------------------------------------

def _sensitivity_frames() -> list[pd.DataFrame]:
    paths = sorted(glob.glob(str(ROOT / "results" / "*" / "analysis" / "sensitivity.parquet")))
    paths += sorted(glob.glob(str(ROOT / "results" / "*" / "bayesian" / "sensitivity.parquet")))
    return [pd.read_parquet(p) for p in paths]


def artifacts_available() -> bool:
    """results/ is gitignored; the artifact checks need a built tree."""
    return bool(_sensitivity_frames())


def sensitivity_counts() -> dict[str, int]:
    """Attempted, fitted and not-estimable variants, from the artifacts."""
    attempted = fitted = not_estimable = 0
    for frame in _sensitivity_frames():
        attempted += len(frame)
        if "status" in frame.columns:
            n_bad = int((frame["status"].astype(str) == "not_estimable").sum())
        else:  # stratum fits record no status; every row was fitted
            n_bad = 0
        not_estimable += n_bad
        fitted += len(frame) - n_bad
    return {
        "attempted": attempted,
        "fitted": fitted,
        "not_estimable": not_estimable,
    }


def _figure4a() -> pd.DataFrame | None:
    path = ROOT / "results" / "report" / "tables" / "Figure4a_sensitivity.parquet"
    return pd.read_parquet(path) if path.exists() else None


def check_prose_counts_trace_to_artifacts() -> list[str]:
    """Counts describing the analysis as a whole must match the artifacts.

    These are the numbers that have no single artifact cell behind them, so
    the per-quantity verification cannot reach them, and they are exactly the
    ones that drift when later revisions add fits.
    """
    failures: list[str] = []
    # Parse failures are not repeated here: check_prose_is_internally_consistent
    # reports them, runs in every invocation, and needs no artifacts, so an
    # unparseable manuscript already fails loudly exactly once.
    values, _ = _parse_prose_counts(manuscript_text())
    counts = sensitivity_counts()

    for key in ("attempted", "fitted", "not_estimable"):
        if key in values and values[key] != counts[key]:
            failures.append(
                f"manuscript says {values[key]} {key} sensitivity variants; "
                f"the artifacts hold {counts[key]}"
            )

    # Figure 4A's legend counts the estimable rows and the deposits.  Whether
    # that row count agrees with section 2.9 is a question about the prose
    # alone, and is asked by check_prose_is_internally_consistent.
    frame = _figure4a()
    if frame is not None:
        if "figure4a_rows" in values and values["figure4a_rows"] != len(frame):
            failures.append(
                f"Figure 4A legend says {values['figure4a_rows']} rows; the "
                f"figure table holds {len(frame)}"
            )
        n_deposits = int(frame["dataset"].nunique())
        if "figure4a_deposits" in values and values["figure4a_deposits"] != n_deposits:
            failures.append(
                f"Figure 4A legend says {values['figure4a_deposits']} deposits; "
                f"the figure table holds {n_deposits}"
            )
    return failures


def check_registry_counts() -> list[str]:
    """"Twenty-five candidates ... five reached a model" must match config."""
    failures: list[str] = []
    text = manuscript_text()
    flat = re.sub(r"\s+", " ", text)

    spec = yaml.safe_load((ROOT / "config" / "screening_candidates.yaml").read_text())
    n_candidates = len(spec["candidates"])

    for pattern in (
        r"([A-Za-z\-]+) candidates were screened",
        r"all ([a-z\-]+) with the fields that decided",
        r"registry of ([a-z\-]+) candidate datasets",
    ):
        match = re.search(pattern, flat)
        if match is None:
            failures.append(f"manuscript no longer matches {pattern!r}")
            continue
        claimed = _as_int(match.group(1))
        if claimed != n_candidates:
            failures.append(
                f"manuscript says {claimed} candidates; the registry holds "
                f"{n_candidates}"
            )

    frame = _figure4a()
    if frame is not None:
        match = re.search(r"([A-Za-z\-]+) reached a fitted model", flat)
        if match is not None:
            claimed = _as_int(match.group(1))
            fitted = frame["dataset"].nunique()
            if claimed != fitted:
                failures.append(
                    f"manuscript says {claimed} deposits reached a model; the "
                    f"artifacts carry {fitted}"
                )
    return failures


# --------------------------------------------------------------------------

# --------------------------------------------------------------------------
# Check 6: the manuscript's count of AI-assisted commits is still true.
#
# Section 10 states how many commits credit an AI assistant. That number is
# the one claim in the manuscript which goes stale on its own, without anyone
# touching the prose, because every further assisted commit raises it. So the
# claim is written as a floor -- "more than ninety" -- and this check holds
# the floor to the largest round decade strictly below the real count. A floor
# can then never be false, and never drifts more than ten behind.
# --------------------------------------------------------------------------

_AI_TRAILER = "Co-Authored-By: Claude"
_AI_CLAIM = re.compile(r"more than ([a-z]+(?:[- ][a-z]+)*) commits crediting it")


def _git(*args: str) -> str | None:
    """Run git in the repository; None if it cannot answer."""
    try:
        done = subprocess.run(
            ("git", "-C", str(ROOT), *args),
            capture_output=True, text=True, timeout=30, check=False,
        )
    except (OSError, subprocess.SubprocessError):  # pragma: no cover
        return None
    return done.stdout if done.returncode == 0 else None


def history_available() -> bool:
    """False in a shallow clone, where the commit count would be a fiction."""
    if _git("rev-parse", "--git-dir") is None:
        return False
    shallow = _git("rev-parse", "--is-shallow-repository")
    return shallow is not None and shallow.strip() != "true"


def ai_commit_count() -> int:
    out = _git("log", "--fixed-strings", f"--grep={_AI_TRAILER}", "--format=%H")
    assert out is not None, "git log failed in a repository that is not shallow"
    return len([line for line in out.splitlines() if line.strip()])


def expected_floor(count: int) -> int:
    """The largest round decade strictly below count."""
    return max(0, (count - 1) // 10 * 10)


def check_ai_commit_count() -> list[str]:
    text = manuscript_text()
    match = _AI_CLAIM.search(text)
    if match is None:
        return [
            "the generative AI statement no longer claims a commit count; "
            f"expected a phrase matching {_AI_CLAIM.pattern!r}. If the claim "
            "was removed on purpose, remove this check with it."
        ]

    stated = _as_int(match.group(1))
    actual = ai_commit_count()
    wanted = expected_floor(actual)
    if stated == wanted:
        return []

    direction = "false" if stated >= actual else "stale"
    return [
        f"the generative AI statement says 'more than {match.group(1)}' "
        f"commits credit an AI assistant, but the history holds {actual}, so "
        f"the claim is {direction}. Write 'more than {_in_words(wanted)}'."
    ]


def _in_words(value: int) -> str:
    """Inverse of _as_int, for telling the author what to write instead."""
    for word, number in {**NUMBER_WORDS, **_TENS}.items():
        if number == value:
            return word
    if value < 100:
        tens, units = divmod(value, 10)
        return f"{_in_words(tens * 10)}-{_in_words(units)}"
    hundreds, rest = divmod(value, 100)
    head = f"{_in_words(hundreds)} hundred"
    return f"{head} {_in_words(rest)}" if rest else head


# --------------------------------------------------------------------------
# Check 7: the design sweep was run under the configuration the repo declares.
# --------------------------------------------------------------------------

DESIGN_SWEEP = ROOT / "results" / "simulation" / "design.parquet"
DESIGN_RECORD = ROOT / "results" / "simulation" / "run_record_design.json"
GATE_CALIBRATION = ROOT / "results" / "simulation" / "gate_calibration.json"


def design_sweep_available() -> bool:
    return DESIGN_SWEEP.exists() and DESIGN_RECORD.exists()


def check_sweep_matches_declared_config() -> list[str]:
    """The sweep on disk must have been run under config/simulation.yaml.

    This is the general form of a defect that reached the manuscript: the
    published sweep had been generated with 49 lineages per library while the
    config declared 25, so every power figure derived from it was optimistic,
    and nothing in the artifact said so. Recomputing a quoted number from the
    artifact could not catch it, because the artifact and the prose agreed
    with each other and both were wrong. Only comparing the artifact against
    the configuration it claims to implement catches that class, so it is
    checked here rather than left to the eye.
    """
    import json

    failures: list[str] = []
    record = json.loads(DESIGN_RECORD.read_text(encoding="utf-8"))
    declared = yaml.safe_load((ROOT / "config" / "simulation.yaml").read_text())

    recorded = (record.get("config") or {}).get("design")
    if recorded is None:
        return ["the design sweep's run record carries no config block; "
                "it cannot say which configuration produced it"]

    for key, want in (declared.get("design") or {}).items():
        got = recorded.get(key)
        if got != want:
            failures.append(
                f"the design sweep was run with design.{key}={got!r}; "
                f"config/simulation.yaml declares {want!r}. The artifact does "
                "not implement the configuration it claims to."
            )

    environment = record.get("environment")
    if not environment or not environment.get("git_commit"):
        failures.append(
            "the design sweep's run record carries no provenance, so the "
            "artifact cannot say which code produced it"
        )
    return failures


# --------------------------------------------------------------------------
# Check 8: the power figures in the prose are the ones in the sweep.
# --------------------------------------------------------------------------

def _excludes_zero(frame: pd.DataFrame) -> float:
    hit = (frame["beta_lo"] > 0) | (frame["beta_hi"] < 0)
    return float(hit.mean())


def _cell_rate(sweep: pd.DataFrame, n_arm: int, overlap: float, effect: float) -> float:
    cell = sweep[
        (sweep["libraries_per_arm"] == n_arm)
        & (sweep["host_overlap_target"] == overlap)
        & (sweep["beta_U_true"] == effect)
    ]
    return _excludes_zero(cell) * 100.0


def check_power_figures_trace_to_the_sweep() -> list[str]:
    """Every percentage section 3.5 quotes must be recomputable from the sweep.

    The manuscript has twice carried power figures across a re-run of the
    sweep, which is the specific way this project has got a number wrong more
    than once. The sentences are anchored on their surrounding words so that
    rewording the prose fails loudly here rather than silently skipping the
    check.
    """
    failures: list[str] = []
    # The prose is hard-wrapped, so every quoted figure may straddle a line
    # break. Match against a whitespace-normalised copy rather than teaching
    # each pattern to expect newlines in arbitrary places.
    text = " ".join(manuscript_text().split())
    sweep = pd.read_parquet(DESIGN_SWEEP)

    bands = re.search(
        r"the three overlap bands run (\d+)%, (\d+)% and (\d+)% at 60 "
        r"libraries per arm, and (\d+)%, (\d+)% and (\d+)% at 120",
        text,
    )
    if bands is None:
        failures.append(
            "section 3.5's overlap-band sentence no longer matches the pattern "
            "this check reads; update the check with the prose"
        )
    else:
        quoted = [int(g) for g in bands.groups()]
        for value, (n_arm, overlap) in zip(
            quoted,
            [(60, 0.29), (60, 0.50), (60, 0.80), (120, 0.29), (120, 0.50), (120, 0.80)],
        ):
            actual = _cell_rate(sweep, n_arm, overlap, 0.70)
            if abs(actual - value) > 0.5:
                failures.append(
                    f"prose says {value}% at {n_arm} libraries per arm and "
                    f"{overlap:.0%} overlap (effect 0.70); the sweep holds "
                    f"{actual:.1f}%"
                )

    best = re.search(
        r"exclude zero in ([\d.]+)% of replicates \([\d.]+–[\d.]+%\), and the "
        r"next is ([\d.]+)%",
        text,
    )
    if best is None:
        failures.append(
            "section 3.5's best-cell sentence no longer matches the pattern "
            "this check reads; update the check with the prose"
        )
    else:
        rates = sorted(
            (
                _cell_rate(sweep, n, ov, 0.35)
                for n in sweep["libraries_per_arm"].unique()
                for ov in sweep["host_overlap_target"].unique()
            ),
            reverse=True,
        )
        for label, value, actual in (
            ("best cell", float(best.group(1)), rates[0]),
            ("next cell", float(best.group(2)), next(r for r in rates if r < rates[0])),
        ):
            if abs(actual - value) > 0.5:
                failures.append(
                    f"prose says the {label} at He's own effect is {value}%; "
                    f"the sweep holds {actual:.1f}%"
                )

    ceiling = re.search(r"no cell exceeds ([\d.]+)%", text)
    if ceiling is not None:
        null = sweep[sweep["beta_U_true"] == 0.0]
        worst = max(
            _cell_rate(sweep, n, ov, 0.0)
            for n in null["libraries_per_arm"].unique()
            for ov in null["host_overlap_target"].unique()
        )
        if abs(worst - float(ceiling.group(1))) > 0.5:
            failures.append(
                f"prose says no cell exceeds {ceiling.group(1)}% at a true "
                f"effect of zero; the worst cell in the sweep is {worst:.1f}%"
            )
    return failures



# --------------------------------------------------------------------------
# Check 9: section 3.6 counts its fits, so the table must hold that many.
# --------------------------------------------------------------------------

DRAW_SENSITIVITY = (ROOT / "results" / "wuhan_shenzhen_megacities" /
                    "bayesian" / "draw_sensitivity.parquet")


def draw_sensitivity_available() -> bool:
    return DRAW_SENSITIVITY.exists()


def check_draw_sensitivity_grid() -> list[str]:
    """"Six seeds each, 24 fits" must be true of the table Figure 5D plots.

    Running the script with the defaults of the day replaced the 24-fit grid
    with a 16-fit one, because the default seed list had four entries and the
    published artifact had been made by passing six. Nothing failed: the
    table was smaller, the prose still said 24, and Figure 5D would have
    plotted whatever was there. The count is cheap to check, so it is.
    """
    failures: list[str] = []
    text = " ".join(manuscript_text().split())
    table = pd.read_parquet(DRAW_SENSITIVITY)

    claimed = re.search(r"four chains, six seeds each, (\d+) fits", text)
    if claimed is None:
        failures.append(
            "section 3.6's fit-count sentence no longer matches the pattern "
            "this check reads; update the check with the prose"
        )
    elif int(claimed.group(1)) != len(table):
        failures.append(
            f"section 3.6 says {claimed.group(1)} fits; "
            f"draw_sensitivity.parquet holds {len(table)}"
        )

    none_exclude = re.search(r"\*\*None of the (\d+) fits excludes zero\*\*", text)
    if none_exclude is not None:
        n_excluding = int(table["excludes_zero"].sum())
        if int(none_exclude.group(1)) != len(table) or n_excluding:
            failures.append(
                f"section 3.6 says none of {none_exclude.group(1)} fits "
                f"excludes zero; the table holds {len(table)} fits of which "
                f"{n_excluding} exclude zero"
            )
    return failures


# --------------------------------------------------------------------------
# Check 10: section 3.12 quotes an equivalence bound per deposit, and
# section 3.4 quotes exaggeration ratios. Both are read off artifacts.
# --------------------------------------------------------------------------

EQUIVALENCE = ROOT / "results" / "cross_deposit" / "equivalence.json"
DESIGN_ERRORS = ROOT / "results" / "simulation" / "design_errors.json"

#: The deposit each name in section 3.12 stands for. The prose names first
#: authors and the artifacts name directories, and nothing else in the
#: repository carries that mapping, so it is written down here rather than
#: inferred from a substring that would silently match the wrong row.
BOUND_NAMES = {
    "He": "he2022_game_animals",
    "Xiang": "wuhan_shenzhen_megacities",
    "Sun": "shandong_vector_surveillance",
    "Guillebaud": "cambodia_rodent_interfaces",
    "Dubrulle": "madagascar_marojejy_landuse",
}


def equivalence_available() -> bool:
    return EQUIVALENCE.exists() and DESIGN_ERRORS.exists()


def check_equivalence_bounds() -> list[str]:
    """Every bound and exaggeration ratio in the prose must be recomputable.

    These numbers were written into the manuscript from a single run of
    scripts/analyze_equivalence.py and scripts/analyze_design_errors.py. A
    refit, a changed prior or another deposit reaching a model moves them,
    and nothing about the sentences would look wrong afterwards: "bounded
    at 0.0136" reads exactly the same whether or not it is still true. So
    each is checked against the artifact it came from, to the precision the
    prose states it at.
    """
    failures: list[str] = []
    text = " ".join(manuscript_text().split())
    bounds = {r["deposit"]: r["equivalence_bound_95"]
              for r in json.loads(EQUIVALENCE.read_text())["deposits"]}

    claimed = re.search(
        r"the bounds are ([\d.]+) for He, ([\d.]+) for Xiang, "
        r"([\d.]+) for Sun, ([\d.]+) for Guillebaud and "
        r"([\d.]+) for Dubrulle", text)
    if claimed is None:
        failures.append(
            "section 3.12's list of equivalence bounds no longer matches the "
            "pattern this check reads; update the check with the prose")
    else:
        for value, name in zip(claimed.groups(), BOUND_NAMES):
            key = BOUND_NAMES[name]
            if key not in bounds:
                failures.append(
                    f"section 3.12 quotes a bound for {name}, but "
                    f"equivalence.json holds no {key}")
                continue
            want = round(bounds[key], len(value.split(".")[1]))
            if abs(float(value) - want) > 1e-9:
                failures.append(
                    f"section 3.12 says {name} is bounded at {value}; "
                    f"equivalence.json gives {want}")

    cells = {(c["beta_U_true"], c["libraries_per_arm"],
              c["host_overlap_target"]): c
             for c in json.loads(DESIGN_ERRORS.read_text())["cells"]}
    ratios = re.search(
        r"mean absolute effect ([\d.]+) times the truth", text)
    if ratios is None:
        failures.append(
            "section 3.4's exaggeration sentence no longer matches the "
            "pattern this check reads; update the check with the prose")
    else:
        cell = cells.get((0.35, 30, 0.29))
        if cell is None or cell.get("type_m") is None:
            failures.append(
                "section 3.4 quotes an exaggeration ratio at 30 libraries "
                "per arm and 29% overlap; design_errors.json has no such cell")
        else:
            want = round(cell["type_m"], 2)
            if abs(float(ratios.group(1)) - want) > 1e-9:
                failures.append(
                    f"section 3.4 says the exaggeration is "
                    f"{ratios.group(1)}; design_errors.json gives {want}")
    return failures


# --------------------------------------------------------------------------
# Check 11: section 3.5's continuation past 120 libraries per arm.
# --------------------------------------------------------------------------

EXTENDED_SWEEP = (ROOT / "results" / "simulation" / "extended"
                  / "design.parquet")


def extended_sweep_available() -> bool:
    return EXTENDED_SWEEP.exists()


def check_extended_power_figures() -> list[str]:
    """The six percentages past the published grid must trace to their run.

    These come from a separate sweep, written to its own directory so that
    regenerating it cannot disturb the grid Figure S3 plots. A separate
    artifact is also a second thing that can go stale behind the prose,
    which is the failure this file exists to prevent, so the six figures
    are pinned the same way the first grid's are.
    """
    failures: list[str] = []
    text = " ".join(submission_text().split())
    sweep = pd.read_parquet(EXTENDED_SWEEP)

    for band, overlap in ((r"At 29% overlap the share of replicates excluding "
                           r"zero runs (\d+)% at 240, (\d+)% at 480 and "
                           r"(\d+)% at 960", 0.29),
                          (r"At 80% overlap it runs (\d+)%, (\d+)% and "
                           r"(\d+)%", 0.80)):
        found = re.search(band, text)
        if found is None:
            failures.append(
                f"section 3.5's {overlap:.0%}-overlap continuation sentence no "
                f"longer matches the pattern this check reads; update the "
                f"check with the prose")
            continue
        for value, n_arm in zip(found.groups(), (240, 480, 960)):
            cell = sweep[(sweep["libraries_per_arm"] == n_arm)
                         & (sweep["host_overlap_target"] == overlap)]
            if cell.empty:
                failures.append(
                    f"prose quotes {n_arm} libraries per arm at "
                    f"{overlap:.0%} overlap; the extended sweep has no such "
                    f"cell")
                continue
            actual = float(cell["excludes_zero"].mean()) * 100.0
            if abs(actual - int(value)) > 0.5:
                failures.append(
                    f"prose says {value}% at {n_arm} libraries per arm and "
                    f"{overlap:.0%} overlap; the extended sweep holds "
                    f"{actual:.1f}%")
    return failures


# --------------------------------------------------------------------------
# Check 12: the contrasts quoted in Figure 1's legend.
# --------------------------------------------------------------------------

FIGURE1_TABLE = (ROOT / "results" / "report" / "tables"
                 / "Figure1a_result.parquet")

#: The legend names deposits by first author; the artifact by display name.
LEGEND_NAMES = {"He": "He 2022", "Xiang": "Xiang 2026", "Sun": "Sun 2024",
                "Guillebaud": "Guillebaud 2026", "Dubrulle": "Dubrulle 2025"}


def figure1_available() -> bool:
    return FIGURE1_TABLE.exists()


def check_figure1_legend_matches_the_plot() -> list[str]:
    """Every number in Figure 1's legend must be the number plotted.

    A legend is retyped prose sitting beside a generated picture, so it is
    the one place where a refit can leave the text behind. That happened:
    the Xiang contrast was quoted from a report built ten days before the
    model was refitted, and the figure and the legend disagreed in the
    third decimal place while both looked entirely plausible.
    """
    failures: list[str] = []
    text = " ".join(manuscript_text().split())
    frame = pd.read_parquet(FIGURE1_TABLE)

    found = re.search(r"FIGURE 1 \|.*?(?=FIGURE 2 \|)", text)
    if found is None:
        failures.append("Figure 1's legend is no longer findable")
        return failures
    legend = found.group(0)

    for short, display in LEGEND_NAMES.items():
        quoted = re.search(
            rf"{short}, [a-z ]+ minus [a-z\- ]+: "
            rf"(−?[\d.]+) \((?:95% HDI )?(−?[\d.]+), (−?[\d.]+)\)",
            legend)
        if quoted is None:
            failures.append(f"Figure 1's legend no longer quotes {short}")
            continue
        row = frame[frame["dataset"].str.startswith(display)]
        if row.empty:
            failures.append(f"{display} is quoted but not in the plot table")
            continue
        row = row.iloc[0]
        for value, column, label in zip(quoted.groups(),
                                        ("mean", "low", "high"),
                                        ("mean", "HDI low", "HDI high")):
            said = float(value.replace("\u2212", "-"))
            drawn = float(row[column])
            if abs(said - drawn) > 0.00006:
                failures.append(
                    f"Figure 1's legend gives {short} {label} as {said}; "
                    f"the plotted table holds {drawn:.6f}")
    return failures


STATIC_CHECKS = (
    ("declared dimensions are delivered", check_declared_dimensions_are_delivered),
    ("unimplemented dimensions are disclosed", check_unimplemented_dimensions_are_disclosed),
    ("the prose agrees with itself", check_prose_is_internally_consistent),
)

HISTORY_CHECKS = (
    ("the AI commit count is still true", check_ai_commit_count),
)

ARTIFACT_CHECKS = (
    ("prose counts trace to artifacts", check_prose_counts_trace_to_artifacts),
    ("registry counts match the manuscript", check_registry_counts),
)

# These need the simulation study, which a tree built only to the reporting
# stage will not have, so they are gated separately from the rest.
SWEEP_CHECKS = (
    ("the sweep implements the declared config", check_sweep_matches_declared_config),
    ("power figures trace to the sweep", check_power_figures_trace_to_the_sweep),
)

DRAW_CHECKS = (
    ("section 3.6's fit count matches its table", check_draw_sensitivity_grid),
)

EQUIVALENCE_CHECKS = (
    ("the bounds and exaggeration ratios trace to artifacts",
     check_equivalence_bounds),
)

EXTENDED_CHECKS = (
    ("the continued power grid traces to its sweep",
     check_extended_power_figures),
)


# --------------------------------------------------------------------------
# Check 13: Figure 3's ladder legend quotes ELPD per rung, so those numbers
# must be the ones plotted.
# --------------------------------------------------------------------------

LADDER_TABLE = (ROOT / "results" / "report" / "tables"
                / "Figure3d_ladder.parquet")

LADDER_NAMES = {"He": "He 2022", "Xiang": "Xiang 2026"}


def ladder_available() -> bool:
    return LADDER_TABLE.exists()


def check_figure3_legend_matches_the_ladder() -> list[str]:
    """Every rung ELPD in Figure 3's legend must be the one plotted.

    Written after the legend was found quoting Xiang at M0 -184.45 and M3
    -182.10 when the panel plotted -184.72 and -182.14, and naming two of
    the six rungs it drew.  The deposit had been refitted and the legend
    had not, which is the same failure Check 12 was written for on Figure
    1 and the same one the review caught on the Xiang contrast row.  Two
    instances make it a pattern worth a test rather than a fixed typo.
    """
    failures: list[str] = []
    text = " ".join(manuscript_text().split())
    table = pd.read_parquet(LADDER_TABLE)

    for short, prefix in LADDER_NAMES.items():
        m = re.search(rf"{short}: (M0 .+?)\.(?: |$)", text)
        if m is None:
            failures.append(
                f"Figure 3's legend no longer lists {short}'s rungs in the "
                "form this check reads; update the check with the prose")
            continue
        quoted = dict(re.findall(r"(M\w+) (\u2212?[\d.]+)", m.group(1)))
        rows = table[table.dataset.str.startswith(prefix)]
        plotted = {r.model: r.elpd_loo for r in rows.itertuples()}

        missing = sorted(set(plotted) - set(quoted))
        if missing:
            failures.append(
                f"Figure 3 plots {short} rungs the legend does not name: "
                + ", ".join(missing))
        for model, shown in quoted.items():
            if model not in plotted:
                failures.append(
                    f"Figure 3's legend names {short} {model}, which the "
                    "panel does not plot")
                continue
            want = round(plotted[model], 2)
            got = float(shown.replace("\u2212", "-"))
            if abs(got - want) > 0.005:
                failures.append(
                    f"Figure 3's legend gives {short} {model} as {got}, "
                    f"but the panel plots {want}")
    return failures


FIGURE1_CHECKS = (
    ("Figure 1's legend matches what Figure 1 plots",
     check_figure1_legend_matches_the_plot),
)

LADDER_CHECKS = (
    ("Figure 3's legend matches the ladder it plots",
     check_figure3_legend_matches_the_ladder),
)


def main() -> int:
    failures: list[str] = []

    for label, check in STATIC_CHECKS:
        found = check()
        print(f"{'FAIL' if found else 'PASS'}  {label}")
        failures += found

    if history_available():
        for label, check in HISTORY_CHECKS:
            found = check()
            print(f"{'FAIL' if found else 'PASS'}  {label}")
            failures += found
    else:
        print("SKIP  history checks (shallow clone: no commit history to count)")

    if artifacts_available():
        for label, check in ARTIFACT_CHECKS:
            found = check()
            print(f"{'FAIL' if found else 'PASS'}  {label}")
            failures += found
    else:
        print("SKIP  artifact checks (results/ not built in this checkout)")

    if design_sweep_available():
        for label, check in SWEEP_CHECKS:
            found = check()
            print(f"{'FAIL' if found else 'PASS'}  {label}")
            failures += found
    else:
        print("SKIP  sweep checks (results/simulation not built in this checkout)")

    if draw_sensitivity_available():
        for label, check in DRAW_CHECKS:
            found = check()
            print(f"{'FAIL' if found else 'PASS'}  {label}")
            failures += found
    else:
        print("SKIP  draw-sensitivity check (table not built in this checkout)")

    if equivalence_available():
        for label, check in EQUIVALENCE_CHECKS:
            found = check()
            print(f"{'FAIL' if found else 'PASS'}  {label}")
            failures += found
    else:
        print("SKIP  equivalence checks (cross-deposit results not built here)")

    if extended_sweep_available():
        for label, check in EXTENDED_CHECKS:
            found = check()
            print(f"{'FAIL' if found else 'PASS'}  {label}")
            failures += found
    else:
        print("SKIP  extended-sweep check (continuation grid not built here)")

    if ladder_available():
        for label, check in LADDER_CHECKS:
            found = check()
            print(f"{'FAIL' if found else 'PASS'}  {label}")
            failures += found

    if figure1_available():
        for label, check in FIGURE1_CHECKS:
            found = check()
            print(f"{'FAIL' if found else 'PASS'}  {label}")
            failures += found
    else:
        print("SKIP  Figure 1 legend check (report tables not built here)")

    if failures:
        print(f"\n{len(failures)} failure(s):")
        for line in failures:
            print(f"  - {line}")
        return 1
    print("\nall manuscript claims check out")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
