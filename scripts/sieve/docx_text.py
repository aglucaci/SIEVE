"""Read the prose back out of a .docx, with no third-party dependency.

The submission documents are Word files: the Markdown they were once built
from has been removed from the repository. Every manuscript check -- the
verifier's nine checks and the claim tests -- asks questions about the
*prose*, so they need the text of those files, and they have to be able to
get it in CI, where neither pandoc nor python-docx is installed. This reads
`word/document.xml` out of the ZIP with the standard library alone.

What comes back is one line per Word paragraph, which includes each table
cell, in document order. That is deliberately close to what the Markdown
gave: a line-oriented text whose line numbers a failure can cite. It is not
Markdown -- there is no ``**`` around a bold run and no ``|`` between
cells -- which matters only for a check that matches on markup rather than
on words. None do; the checks that strip markup before matching simply find
nothing left to strip.
"""
from __future__ import annotations

import html
import re
import zipfile
from functools import cache
from pathlib import Path

#: Word stores a tab as an element, not a character.
_TAB = re.compile(r"<w:tab\s*/>")
#: A soft or hard break inside a paragraph is still a line to a reader.
_BREAK = re.compile(r"<w:br\s*[^>]*/>")
#: Paragraph ends; each becomes a newline.
_PARA_END = re.compile(r"</w:p>")
#: Everything else in the XML is structure, not text.
_TAG = re.compile(r"<[^>]+>")


def docx_text(path: Path | str) -> str:
    """The visible text of a .docx, one line per paragraph.

    Raises the same errors a missing or unreadable file would raise on a
    ``read_text`` of the Markdown, so callers that guarded for a missing
    source keep working unchanged.
    """
    path = Path(path)
    with zipfile.ZipFile(path) as zf:
        xml = zf.read("word/document.xml").decode("utf-8")
    xml = _TAB.sub("\t", xml)
    xml = _BREAK.sub("\n", xml)
    xml = _PARA_END.sub("\n", xml)
    text = html.unescape(_TAG.sub("", xml))
    # Word writes no blank line between paragraphs; a reader of the Markdown
    # saw one. Collapse runs of blank lines rather than inventing them, so a
    # "within N characters" window spans about what it spanned before.
    return re.sub(r"\n{3,}", "\n\n", text)


@cache
def _cached(path: str, mtime: float, size: int) -> str:
    return docx_text(path)


def read_docx_text(path: Path | str) -> str:
    """``docx_text``, memoized on the file's identity.

    The verifier reads the manuscript eight times in one run and the test
    suite far more often than that; unzipping a 600 KB document each time is
    the difference between a fast suite and a slow one. Keyed on mtime and
    size so a rebuild during a session is picked up.
    """
    path = Path(path)
    st = path.stat()
    return _cached(str(path), st.st_mtime, st.st_size)
