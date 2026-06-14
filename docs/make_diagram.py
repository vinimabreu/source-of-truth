"""Render docs/architecture.png: scattered sources in, one trustworthy answer
out, with the cross-source findings in the middle.

    python docs/make_diagram.py
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.patheffects as pe  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

PURPLE = "#6E56CF"
LIGHT = "#EDE9FB"
INK = "#1F2430"
MUTE = "#6B7280"
PAPER = "#FFFFFF"

fig, ax = plt.subplots(figsize=(12.4, 5.6), dpi=110)
fig.patch.set_facecolor(PAPER)
ax.set_xlim(0, 124)
ax.set_ylim(0, 56)
ax.axis("off")


def box(x, y, w, h, text, *, fill=PAPER, edge=PURPLE, tc=INK, fs=11, bold=False, lw=2.0):
    ax.add_patch(FancyBboxPatch(
        (x, y), w, h, boxstyle="round,pad=0.6,rounding_size=2.2",
        linewidth=lw, edgecolor=edge, facecolor=fill, zorder=2))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center",
            fontsize=fs, color=tc, zorder=3,
            fontweight="bold" if bold else "normal")


def arrow(x1, y1, x2, y2):
    ax.add_patch(FancyArrowPatch(
        (x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=16,
        linewidth=2.0, color=PURPLE, zorder=1))


# title
ax.text(2, 53.2, "source-of-truth", fontsize=17, fontweight="bold", color=INK)
ax.text(2, 49.6, "scattered knowledge in, one trustworthy answer out",
        fontsize=11, color=MUTE)

# scattered sources
ax.text(8.5, 44.5, "scattered sources", fontsize=9.5, color=MUTE, ha="center")
srcs = ["handbook.md", "faq.json", "wiki.html", "policies.txt"]
for i, s in enumerate(srcs):
    box(1, 33.5 - i * 6.2, 15, 4.6, s, edge=PURPLE, fs=9.5, lw=1.4)

# ingest
box(21, 19.5, 13, 14, "ingest\n\nparse +\nprovenance +\ncontent hash",
    fill=LIGHT, edge=PURPLE, fs=9.5)
for i in range(4):
    arrow(16.2, 35.8 - i * 6.2, 20.6, 27 + (1.5 - i) * 1.2)

# centralize
box(39, 14.5, 24, 24, "", fill=PAPER, edge=PURPLE, lw=2.4)
ax.text(51, 35.4, "centralize", ha="center", fontsize=12, fontweight="bold", color=PURPLE)
box(41.5, 28.2, 19, 4.4, "BM25 index", fill=LIGHT, edge=PURPLE, fs=9.5, lw=1.2)
box(41.5, 22.6, 19, 4.4, "conflict + duplicate", fill=LIGHT, edge=PURPLE, fs=9.5, lw=1.2)
box(41.5, 17.0, 19, 4.4, "staleness", fill=LIGHT, edge=PURPLE, fs=9.5, lw=1.2)
arrow(34.4, 26.5, 38.6, 26.5)

# findings callout (what the cross-source view surfaces)
ax.text(51, 11.5, "2 conflicts  .  1 duplicate  .  1 stale source",
        ha="center", fontsize=9.5, color=PURPLE, fontweight="bold")

# ask
box(70, 19.5, 16, 14, "ask\n\nretrieve +\nfloor", fill=LIGHT, edge=PURPLE, fs=9.5)
arrow(63.2, 26.5, 69.6, 26.5)

# outcomes
box(92, 33.3, 30, 10.0,
    "grounded answer + citations\nflagged [contested] / [stale]",
    fill=PAPER, edge=PURPLE, fs=9.5, tc=INK)
box(92, 19.0, 30, 8.6, "\"I don't know\"\nwhen it is not in the sources",
    fill=PAPER, edge=MUTE, tc=MUTE, fs=9.5, lw=1.4)
arrow(86.2, 28.5, 91.6, 37.0)
arrow(86.2, 24.5, 91.6, 23.3)

# tagline
tag = ax.text(62, 4.4, "the model proposes, the code disposes",
              ha="center", fontsize=11.5, style="italic", color=PURPLE, fontweight="bold")
tag.set_path_effects([pe.withStroke(linewidth=3, foreground=PAPER)])

out = Path(__file__).resolve().parent / "architecture.png"
fig.savefig(out, bbox_inches="tight", facecolor=PAPER, pad_inches=0.25)
print(f"wrote {out}")
