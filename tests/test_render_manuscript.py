"""The render script's pure parts, checked without pandoc or Chrome.

The conversion itself needs two external binaries that are not in
`requirements-ci.txt` and are not present on a CI runner, so nothing here
invokes them. What is checked is the part that would fail silently: the
styling that must reach the file, the title block that must be removed only
when it is there, and the errors that must name the missing tool rather than
surfacing as a traceback from `subprocess`.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import render_manuscript as rm

HEAD = "<html><head><meta charset='utf-8'></head><body><p>x</p></body></html>"


def test_injected_css_lands_last_in_the_head():
    """Last in the head is what makes it win over pandoc's own styling."""
    out = rm.inject(HEAD, rm.SCREEN_CSS)
    assert out.index(rm.SCREEN_CSS) < out.index("</head>")
    assert out.index("<meta charset='utf-8'>") < out.index(rm.SCREEN_CSS)
    assert "<p>x</p>" in out


def test_html_without_a_head_is_an_error_not_a_silent_pass():
    with pytest.raises(RuntimeError, match="no </head>"):
        rm.inject("<html><body>x</body></html>", rm.SCREEN_CSS)


def test_print_css_overrides_the_screen_rules_it_has_to():
    """On paper the screen rules would print the grey field and a short measure."""
    for undone in ("max-width:none", "box-shadow:none", "background:#fff"):
        assert undone in rm.PRINT_CSS
    assert "@page" in rm.PRINT_CSS
    assert "break-inside: avoid" in rm.PRINT_CSS


def test_the_title_block_is_removed_when_present():
    html = HEAD.replace(
        "<body>",
        '<body><header id="title-block-header"><h1 class="title">Doc</h1></header>',
    )
    assert rm.TITLE_BLOCK.sub("", html, count=1).count("Doc") == 0


def test_an_absent_title_block_leaves_the_document_alone():
    """Most runs have none, and a no-op must stay a no-op."""
    assert rm.TITLE_BLOCK.sub("", HEAD, count=1) == HEAD


def test_a_missing_tool_names_itself_and_where_it_was_sought():
    with pytest.raises(RuntimeError) as exc:
        rm.find_tool(("no-such-binary",), ("/nonexistent/path",), "pandoc", "nothing converts")
    message = str(exc.value)
    assert "pandoc" in message
    assert "nothing converts" in message
    assert "/nonexistent/path" in message


def test_a_missing_document_is_reported_before_any_tool_is_looked_for():
    """Otherwise a typo in the path reads as a missing pandoc."""
    with pytest.raises(RuntimeError, match="no such document"):
        rm.render(Path("docs/does_not_exist.docx"), Path("docs"))


def test_asking_for_neither_output_exits_rather_than_writing_nothing():
    assert rm.main(["--no-html", "--no-pdf"]) == 2


def test_the_default_document_is_the_live_manuscript():
    assert rm.DEFAULT_DOCX == Path("docs/FRONTIERS_MANUSCRIPT.docx")
    assert rm.DEFAULT_DOCX.is_file(), "the default points at a document that is not there"
