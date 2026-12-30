"""The submission manifest must describe the files that exist now.

docs/SUBMISSION.md records a hash per submitted document, and the whole
value of that record is that it was true when the checks last ran. A
document edited in Word afterwards leaves the manifest reading exactly as
it did before, which is the one failure a manifest is supposed to prevent.

So the hashes are checked rather than trusted, and the manifest is treated
as generated output: if it no longer matches the files, it is stale and
must be regenerated, not edited.
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "docs" / "SUBMISSION.md"


def _rows() -> list[tuple[str, str]]:
    """(filename, recorded hash) for every row of the documents table."""
    text = MANIFEST.read_text()
    table = text.split("## Upload these", 1)[1].split("##", 1)[0]
    return re.findall(r"^\| `([^`]+)` \|.*\| `([0-9a-f]+)` \|$",
                      table, re.M)


def test_the_manifest_lists_every_submitted_document() -> None:
    rows = _rows()
    assert len(rows) == 4, rows
    assert {name for name, _ in rows} == {
        "FRONTIERS_MANUSCRIPT.docx", "COVER_LETTER.docx",
        "SUPPLEMENTARY.docx", "SUPPLEMENTARY_TABLE_S1.docx"}


def test_every_recorded_hash_matches_the_file_on_disk() -> None:
    """A stale hash means the manifest predates the file it describes."""
    stale = []
    for name, recorded in _rows():
        path = ROOT / "docs" / name
        assert path.exists(), name
        actual = hashlib.sha256(path.read_bytes()).hexdigest()[:16]
        if actual != recorded:
            stale.append(f"{name}: manifest says {recorded}, file is {actual}")
    assert not stale, (
        "docs/SUBMISSION.md is stale; regenerate it with:\n"
        "  PYTHONPATH=scripts python scripts/make_submission_manifest.py\n"
        + "\n".join(stale))


def test_the_measured_word_count_is_under_the_limit() -> None:
    """Frontiers Original Research allows 12,000 words of main body.

    The manuscript no longer declares this on its first page, so the
    manifest measures it. A measured number that stops parsing means the
    generator stopped finding the body, which is itself worth failing on.
    """
    found = re.search(r"Word count ([\d,]+)", MANIFEST.read_text())
    assert found is not None, (
        "the manifest no longer carries a word count; regenerate it with "
        "scripts/make_submission_manifest.py")
    assert int(found.group(1).replace(",", "")) <= 12000, found.group(1)


def test_every_figure_the_manifest_lists_has_its_tracked_pdf() -> None:
    """The PNGs are untracked on purpose; the PDFs are the tracked copy.

    The figures are uploaded inside the manuscript, not beside it, so these
    files are what production asks for later rather than what goes to the
    submission form. They still have to exist and be listed correctly.
    """
    text = MANIFEST.read_text()
    table = text.split("\n## Figures\n", 1)[1].split("\n## ", 1)[0]
    figures = re.findall(r"^\| (Figure\S+) \| (\S+) \| (\S+) \|", table, re.M)
    assert len(figures) == 8, figures
    for name, where, tracked in figures:
        assert tracked == "yes", (name, tracked)
        assert (ROOT / "docs" / "figures" / f"{name}.pdf").exists(), name
        # The main figures ride in the manuscript, the rest in the
        # supplementary document. Saying so wrongly sends somebody
        # looking for a figure in a file that does not hold it.
        document = ("FRONTIERS_MANUSCRIPT.docx" if where == "manuscript"
                    else "SUPPLEMENTARY.docx")
        assert name.startswith("FigureS") == (where == "supplementary"), (
            name, where)
        assert (ROOT / "docs" / document).exists(), document
    # S2 was never generated, and must not quietly appear in this list.
    assert "FigureS2" not in [n for n, _, _ in figures]
