"""Render a manuscript .docx to HTML and PDF, for reading rather than for submission.

The .docx in `docs/` is the submission. This script makes two copies of it
that are easier to look at: a single self-contained HTML file with the
figures embedded, and a paginated PDF. Neither is the artifact a journal
receives, and neither is tracked.

Why a script and not two commands remembered from a terminal. The pandoc
invocation needs four flags to produce a file that stands alone, then its
output needs a title block removed that pandoc inserts and the document
does not contain, then the PDF needs print rules the screen copy must not
have. Reconstructing that by hand is right exactly once and quietly wrong
afterwards -- the same defect `sync_manuscript_figures.py` exists to
prevent, one directory over.

Why the output is untracked. A render is a second copy of the manuscript.
Tracked, it stops agreeing with the .docx the moment the .docx changes, and
`verify_manuscript.py` reads the .docx alone, so nothing in this repository
would notice the disagreement. Untracked, a stale render costs a re-run.
The script warns on stderr if an output path is not ignored by git, which
is the case to fix in `.gitignore` rather than to live with.

This needs two tools that are not Python packages and are not in
`requirements-ci.txt`, so it does not run in CI:

  pandoc            the .docx to HTML conversion
  Google Chrome     the HTML to PDF conversion, headless

Chrome runs under a throwaway profile in a temporary directory, removed
afterwards, so a render never touches the browser profile in use.

Run:  python scripts/render_manuscript.py
      python scripts/render_manuscript.py docs/SUPPLEMENTARY.docx
      python scripts/render_manuscript.py --no-pdf
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

DEFAULT_DOCX = Path("docs/FRONTIERS_MANUSCRIPT.docx")

#: Looked for in order. `shutil.which` is tried first for each name, so a
#: copy on PATH wins over one in /Applications.
CHROME_NAMES = ("google-chrome", "chromium", "chrome")
CHROME_PATHS = (
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
)
#: Anaconda installs pandoc here and does not always put it on PATH.
PANDOC_PATHS = ("/opt/anaconda3/bin/pandoc", "/usr/local/bin/pandoc", "/opt/homebrew/bin/pandoc")

#: Screen styling. The page is held at 7 inches on a grey field so the
#: measure matches the printed one rather than the window's width, which at
#: 11pt justified would otherwise run to 200 characters on a wide display.
SCREEN_CSS = """<style>
html { background:#525659; }
body { font-family:Arial,Helvetica,sans-serif; font-size:11pt; line-height:1.5;
       text-align:justify; max-width:7.0in; margin:0 auto; padding:1in 0.9in;
       background:#fff; color:#111; box-shadow:0 0 14px rgba(0,0,0,.45); }
h1 { font-size:16pt; text-align:left; line-height:1.3; }
h2 { font-size:12.5pt; text-align:left; margin-top:1.5em; }
h3 { font-size:11.5pt; text-align:left; margin-top:1.2em; }
img { max-width:100%; height:auto; display:block; margin:1em auto; }
table { border-collapse:collapse; font-size:9.5pt; margin:1em 0; width:100%; }
th,td { border:1px solid #bbb; padding:3px 6px; text-align:left; vertical-align:top; }
th { background:#f2f2f2; }
p { margin:0 0 .65em 0; }
</style>
"""

#: Print styling, added only to the copy Chrome prints. The screen rules
#: above centre a fixed-width page inside a grey field, which on paper would
#: print the grey and waste the margin, so they are overridden here. The
#: break rules keep a figure with its legend and stop a table splitting: a
#: legend stranded on the page after its figure is the one defect in a
#: render that a reader is likely to mistake for a defect in the manuscript.
PRINT_CSS = """<style>
@page { size: Letter; margin: 1in 0.95in; }
html { background:#fff; }
body { max-width:none; margin:0; padding:0; box-shadow:none;
       font-size:11pt; line-height:1.5; }
h2, h3 { break-after: avoid; page-break-after: avoid; }
p { orphans:3; widows:3; }
img { break-inside: avoid; page-break-inside: avoid; max-width:100%; }
table { break-inside: avoid; page-break-inside: avoid; font-size:9pt; }
</style>
"""

#: pandoc writes a title block when the .docx carries a core-properties
#: title, and the manuscript already opens with its own title as a heading,
#: so the block renders as a duplicate title in a different style. Most runs
#: find nothing to remove; it is stripped when present rather than left to
#: appear the first time somebody fills that field in Word.
TITLE_BLOCK = re.compile(r'<header id="title-block-header">.*?</header>\n?', re.S)


def find_tool(names: tuple[str, ...], paths: tuple[str, ...], what: str, why: str) -> str:
    """Locate an external binary, or say plainly what to install and why."""
    for name in names:
        found = shutil.which(name)
        if found:
            return found
    for path in paths:
        if Path(path).is_file():
            return path
    raise RuntimeError(
        f"{what} not found, so {why}. Looked for {', '.join(names) or 'nothing'} on PATH "
        f"and at: {', '.join(paths)}."
    )


def find_pandoc() -> str:
    return find_tool(("pandoc",), PANDOC_PATHS, "pandoc", "the .docx cannot be converted")


def find_chrome() -> str:
    return find_tool(CHROME_NAMES, CHROME_PATHS, "Chrome", "the PDF cannot be printed")


def build_html(docx: Path, dest: Path, pandoc: str) -> Path:
    """Convert to one self-contained HTML file, figures embedded as data URIs.

    ``--embed-resources`` is what makes the file standalone: without it
    pandoc writes the images beside the HTML and the file is useless when
    sent on its own, which is the main thing this render is for.
    """
    raw = dest.with_suffix(".pandoc.html")
    subprocess.run(
        [pandoc, str(docx), "--standalone", "--embed-resources", "--mathml", "-o", str(raw)],
        check=True,
    )
    html = raw.read_text(encoding="utf-8")
    raw.unlink()

    html = TITLE_BLOCK.sub("", html, count=1)
    dest.write_text(inject(html, SCREEN_CSS), encoding="utf-8")
    return dest


def inject(html: str, css: str) -> str:
    """Put a stylesheet last in the head, so it wins over pandoc's own."""
    if "</head>" not in html:
        raise RuntimeError("the converted HTML has no </head>, so styling cannot be added")
    return html.replace("</head>", css + "</head>", 1)


def build_pdf(html_path: Path, dest: Path, chrome: str) -> Path:
    """Print the HTML through headless Chrome, under a throwaway profile."""
    html = html_path.read_text(encoding="utf-8")
    with tempfile.TemporaryDirectory() as tmp:
        printable = Path(tmp) / "print.html"
        printable.write_text(inject(html, PRINT_CSS), encoding="utf-8")
        result = subprocess.run(
            [
                chrome,
                "--headless=new",
                "--disable-gpu",
                "--no-first-run",
                "--no-default-browser-check",
                f"--user-data-dir={Path(tmp) / 'profile'}",
                "--no-pdf-header-footer",
                f"--print-to-pdf={dest}",
                printable.as_uri(),
            ],
            capture_output=True,
            text=True,
        )
    if not dest.is_file():
        tail = (result.stderr or result.stdout or "").strip().splitlines()[-3:]
        raise RuntimeError("Chrome wrote no PDF. Last output: " + " / ".join(tail))
    return dest


def warn_if_tracked(path: Path) -> None:
    """A render git would track is a second copy of the manuscript."""
    try:
        ignored = subprocess.run(
            ["git", "check-ignore", "-q", str(path)], capture_output=True
        ).returncode == 0
    except OSError:
        return
    if not ignored:
        print(
            f"  warning: {path} is not ignored by git. A tracked render stops agreeing "
            f"with the .docx as soon as it changes, and nothing here would catch that. "
            f"Add it to .gitignore.",
            file=sys.stderr,
        )


def render(docx: Path, out_dir: Path, want_html: bool = True, want_pdf: bool = True) -> dict:
    if not docx.is_file():
        raise RuntimeError(f"no such document: {docx}")
    lock = docx.parent / f"~${docx.name}"
    if lock.exists():
        print(
            f"  warning: {lock.name} is present, so Word has {docx.name} open. "
            f"Unsaved edits are not on disk and will not appear in this render.",
            file=sys.stderr,
        )
    out_dir.mkdir(parents=True, exist_ok=True)

    written: dict[str, Path] = {}
    html_path = out_dir / f"{docx.stem}.html"
    if want_html or want_pdf:
        build_html(docx, html_path, find_pandoc())
        written["html"] = html_path
    if want_pdf:
        written["pdf"] = build_pdf(html_path, out_dir / f"{docx.stem}.pdf", find_chrome())
    if not want_html:
        html_path.unlink()
        del written["html"]
    return {"source": docx, "written": written}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("docx", nargs="?", default=DEFAULT_DOCX, type=Path)
    ap.add_argument("--out-dir", type=Path, default=None, help="default: beside the .docx")
    ap.add_argument("--no-html", action="store_true", help="write only the PDF")
    ap.add_argument("--no-pdf", action="store_true", help="write only the HTML")
    args = ap.parse_args(argv)

    if args.no_html and args.no_pdf:
        print("nothing to do: --no-html and --no-pdf leave no output", file=sys.stderr)
        return 2

    try:
        record = render(
            args.docx,
            args.out_dir or args.docx.parent,
            want_html=not args.no_html,
            want_pdf=not args.no_pdf,
        )
    except (RuntimeError, subprocess.CalledProcessError) as exc:
        print(f"render failed: {exc}", file=sys.stderr)
        return 1

    for kind, path in record["written"].items():
        warn_if_tracked(path)
        print(f"  {kind:4} {path}  ({path.stat().st_size / 1_048_576:.1f} MB)")
    print(f"rendered {record['source']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
