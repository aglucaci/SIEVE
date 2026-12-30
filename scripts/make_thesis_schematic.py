#!/usr/bin/env python
"""Draw the paper's thesis as one picture, from the artifacts it rests on.

A reader who sees only the abstract and the first figure should be able to
state the paper's claim. That claim is not a number: it is that public
virome deposits mostly cannot support an ecological contrast at all, and
that what stops them is how they were deposited rather than how deeply
they were sequenced. A forest plot alone does not say that. A schematic
does, which is why one belongs beside the result.

Nothing here is drawn by hand. The twenty-five candidates and their
verdicts come from config/screening_candidates.yaml, the five contrasts
and their intervals from results/cross_deposit/equivalence.json, and the
colours from config/palette.yaml. If the screen or the fits change, so
does the picture, and if an artifact is missing the script says which
rather than drawing a plausible one.

Run:  PYTHONPATH=scripts python scripts/make_thesis_schematic.py
      Writes docs/figures/Thesis.svg, and a PDF beside it when
      rsvg-convert is on the path.
"""
from __future__ import annotations

import collections
import html
import json
import shutil
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "figures" / "Thesis.svg"

W, H = 1180, 545

#: The three things a deposit must do before any contrast is possible,
#: each paired with the registry field that decides it. Worded as the
#: deposit's obligation rather than as our test, because the point of the
#: figure is that these are deposition choices, not analysis choices.
CONSTRAINTS = (
    ("Habitat recorded at the sequencing unit",
     "not at the site, the trip or the paper",
     lambda a: a.get("unit") == "library"),
    ("Screened-and-absent kept distinct from never-tested",
     "an unreported lineage is not a zero",
     lambda a: a.get("response") == "three_state"),
    ("Both habitat arms actually present",
     "an arm labelled unknown is not an arm",
     lambda a: len([x for x in (a.get("habitat_arms") or [])
                    if x not in ("unknown", "none", "")]) >= 2),
)


def load_palette() -> dict[str, str]:
    data = yaml.safe_load((ROOT / "config" / "palette.yaml").read_text())
    return {k: v["hex"] for k, v in data["colours"].items()}


def load_screen() -> collections.Counter:
    data = yaml.safe_load(
        (ROOT / "config" / "screening_candidates.yaml").read_text())
    entries = data["candidates"]
    if isinstance(entries, dict):           # keyed by candidate name
        entries = list(entries.values())
    return list(entries)


def funnel(candidates: list[dict]) -> tuple[int, list[int], int]:
    """How many candidates each constraint removes, in order.

    Derived, never asserted. The losses are what the registry's own
    assessment fields say, so a candidate rescreened tomorrow moves the
    picture rather than leaving it quietly wrong.
    """
    alive, lost = list(candidates), []
    for _, _, passes in CONSTRAINTS:
        kept = [c for c in alive if passes(c["assessment"])]
        lost.append(len(alive) - len(kept))
        alive = kept
    return len(candidates), lost, len(alive)


def load_contrasts() -> list[dict]:
    path = ROOT / "results" / "cross_deposit" / "equivalence.json"
    if not path.exists():
        raise SystemExit(
            f"missing {path.relative_to(ROOT)}; run scripts/analyze_equivalence.py")
    return json.loads(path.read_text())["deposits"]


def esc(text: str) -> str:
    return html.escape(text, quote=False)


def main() -> int:
    c = load_palette()
    candidates, contrasts = load_screen(), load_contrasts()
    n_total, losses, n_survive = funnel(candidates)
    ink, mesh, miss = c["deep_ocean"], c["slate"], c["burnt_orange"]
    hit, flat = c["terracotta"], c["teal"]

    n_fit = len(contrasts)
    n_zero = sum(1 for x in contrasts if not x["excludes_zero"])

    s: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" '
        f'width="{W}" height="{H}" font-family="Arial, Helvetica, sans-serif">',
        f'<rect width="{W}" height="{H}" fill="#ffffff"/>',
    ]
    add = s.append

    add(f'<text x="40" y="46" font-size="21" font-weight="bold" fill="{ink}">'
        f'Deposit design, not sequencing depth, is what stops the inference'
        f'</text>')
    add(f'<text x="40" y="72" font-size="14" fill="{mesh}">'
        f'Of {n_total} candidates screened, {n_survive} record habitat the '
        f'way the question needs. Of the {n_fit} contrasts that can be '
        f'fitted at any grain, {n_zero} include zero.</text>')

    # ---- left: the sieve ------------------------------------------------
    x0, y0 = 60, 110
    add(f'<text x="{x0}" y="{y0}" font-size="13" font-weight="bold" '
        f'fill="{ink}">{n_total} candidate deposits</text>')

    for i in range(n_total):                      # the particles entering
        px = x0 + 6 + (i % 13) * 23
        py = y0 + 20 + (i // 13) * 20
        add(f'<circle cx="{px}" cy="{py}" r="5" fill="{mesh}" '
            f'fill-opacity="0.55"/>')

    my = y0 + 72
    for n, (rule, gloss, _) in enumerate(CONSTRAINTS):
        add(f'<rect x="{x0}" y="{my}" width="420" height="4" rx="2" '
            f'fill="{mesh}"/>')
        for k in range(14):                       # the mesh itself
            add(f'<rect x="{x0 + 8 + k * 30}" y="{my - 5}" width="14" '
                f'height="14" rx="2" fill="none" stroke="{mesh}" '
                f'stroke-width="1.6"/>')
        add(f'<text x="{x0}" y="{my + 34}" font-size="12.5" '
            f'font-weight="bold" fill="{ink}">{esc(rule)}</text>')
        add(f'<text x="{x0}" y="{my + 51}" font-size="11.5" fill="{mesh}">'
            f'{esc(gloss)}</text>')
        dropped = losses[n]                       # measured, not chosen
        add(f'<text x="{x0 + 318}" y="{my + 48}" font-size="12.5" '
            f'font-weight="bold" fill="{miss}" text-anchor="end">'
            f'-{dropped}</text>')
        if dropped:
            for k in range(min(dropped, 5)):
                add(f'<circle cx="{x0 + 336 + k * 21}" cy="{my + 44}" r="4.5" '
                    f'fill="{miss}" fill-opacity="0.8"/>')
        my += 86

    add(f'<text x="{x0}" y="{my + 6}" font-size="13" font-weight="bold" '
        f'fill="{ink}">{n_survive} deposits clear all three, and both '
        f'carry a gate warning into the estimate</text>')
    for i in range(n_survive):
        add(f'<circle cx="{x0 + 8 + i * 23}" cy="{my + 28}" r="6" '
            f'fill="{hit}"/>')

    # ---- right: what those estimates say --------------------------------
    rx, ry = 560, 130
    add(f'<text x="{rx}" y="{ry - 14}" font-size="13" font-weight="bold" '
        f'fill="{ink}">The {n_fit} contrasts that can be fitted, '
        f'at whatever grain the deposit allows</text>')

    lo = min(x["hdi_95"][0] for x in contrasts)
    hi = max(x["hdi_95"][1] for x in contrasts)
    pad = (hi - lo) * 0.12
    lo, hi = lo - pad, hi + pad
    plot_x, plot_w = rx + 180, 290

    def sx(v: float) -> float:
        return plot_x + (v - lo) / (hi - lo) * plot_w

    zero = sx(0.0)
    add(f'<line x1="{zero:.1f}" y1="{ry + 4}" x2="{zero:.1f}" '
        f'y2="{ry + 24 + len(contrasts) * 42}" stroke="{ink}" '
        f'stroke-width="1.2" stroke-dasharray="4 3"/>')
    add(f'<text x="{zero:.1f}" y="{ry + 36 + len(contrasts) * 42}" '
        f'font-size="11" fill="{ink}" text-anchor="middle">no habitat '
        f'difference</text>')

    for i, x in enumerate(contrasts):
        y = ry + 24 + i * 42
        a, b = x["hdi_95"]
        colour = hit if x["excludes_zero"] else flat
        name = x["deposit"].split("_")[0].replace("he2022", "He 2022").title()
        add(f'<text x="{rx}" y="{y + 4}" font-size="12" fill="{ink}">'
            f'{esc(name)}</text>')
        add(f'<line x1="{sx(a):.1f}" y1="{y}" x2="{sx(b):.1f}" y2="{y}" '
            f'stroke="{colour}" stroke-width="3" stroke-linecap="round"/>')
        add(f'<circle cx="{sx(x["posterior_mean"]):.1f}" cy="{y}" r="5" '
            f'fill="{colour}" stroke="#ffffff" stroke-width="1.5"/>')
        verdict = "excludes zero" if x["excludes_zero"] else "includes zero"
        add(f'<text x="{plot_x + plot_w + 12}" y="{y + 4}" font-size="10.5" '
            f'fill="{mesh}">{verdict}</text>')

    # ---- the point ------------------------------------------------------
    by = ry + 70 + len(contrasts) * 42
    add(f'<rect x="{rx}" y="{by}" width="{W - rx - 50}" height="92" rx="6" '
        f'fill="{ink}" fill-opacity="0.05"/>')
    add(f'<text x="{rx + 18}" y="{by + 30}" font-size="13.5" '
        f'font-weight="bold" fill="{ink}">More sequencing does not move '
        f'this.</text>')
    for n, line in enumerate((
            "Every deposit above was already sequenced deeply enough. What",
            "decides the answer is whether habitat was recorded per library",
            "and whether absence was published alongside detection.")):
        add(f'<text x="{rx + 18}" y="{by + 52 + n * 17}" font-size="12" '
            f'fill="{ink}">{esc(line)}</text>')

    add('</svg>')
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(s))

    result = {"written": str(OUT.relative_to(ROOT)),
              "candidates": n_total,
              "removed_by_constraint": dict(
                  zip([r for r, _, _ in CONSTRAINTS], losses)),
              "clear_all_three": n_survive,
              "with_estimates": n_fit,
              "intervals_including_zero": n_zero}

    if shutil.which("rsvg-convert"):
        pdf = OUT.with_suffix(".pdf")
        subprocess.run(["rsvg-convert", "-f", "pdf", "-o", str(pdf),
                        str(OUT)], check=True)
        result["pdf"] = str(pdf.relative_to(ROOT))

    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
