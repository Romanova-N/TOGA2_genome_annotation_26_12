"""Plotting functions, shared colors and style for all Python notebooks."""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

# Okabe-Ito palette (colorblind-friendly), used for the categories of BUSCO / OMArk / TOGA2 classes.
OKABE_ITO = ["#0072B2", "#56B4E9", "#E69F00", "#D55E00", "#009E73", "#F0E442", "#CC79A7", "#999999"]

# Categories always in the same order and color.
BUSCO_COLORS = {"busco_S": "#0072B2", "busco_D": "#56B4E9", "busco_F": "#E69F00", "busco_M": "#D55E00"}
BUSCO_LABELS = {
    "busco_S": "complete, single",
    "busco_D": "complete, duplicated",
    "busco_F": "fragmented",
    "busco_M": "missing",
}
OMARK_COMPLETENESS_COLORS = {"omark_single": "#0072B2", "omark_duplicated": "#56B4E9", "omark_missing": "#D55E00"}
OMARK_CONSISTENCY_COLORS = {
    "omark_consistent": "#009E73",
    "omark_inconsistent": "#E69F00",
    "omark_contaminant": "#D55E00",
    "omark_unknown": "#999999",
}
TOGA2_CLASS_COLORS = {
    "toga2_FI": "#0072B2",
    "toga2_I": "#56B4E9",
    "toga2_PI": "#009E73",
    "toga2_UL": "#E69F00",
    "toga2_L": "#D55E00",
    "toga2_M": "#999999",
}
TOGA2_CLASS_LABELS = {
    "toga2_FI": "fully intact",
    "toga2_I": "intact",
    "toga2_PI": "partially intact",
    "toga2_UL": "uncertain loss",
    "toga2_L": "lost",
    "toga2_M": "missing",
}
# Which reference run(s) support an S3 gene (step 07)
REFERENCE_SUPPORT_COLORS = {"both": "#009E73", "csia_Csi_T2T_1.0": "#0072B2", "amis_rAllMis1": "#CC79A7"}

# Gene drawings (step 11): coding part and UTR of the exons
UTR_COLORS = {"coding": "#0072B2", "UTR": "#E69F00"}


def stacked_bars(
    table: pd.DataFrame, colors: dict[str, str], labels: dict[str, str] | None, title: str, xlabel: str
) -> plt.Figure:
    """Horizontal stacked bars: one bar per row of `table` (index = bar label), one segment per column in `colors`.

    Used in: notebooks/09_summary.ipynb
    """
    labels = labels or {column: column.split("_", 1)[1] for column in colors}
    fig, ax = plt.subplots(figsize=(8, 0.45 * len(table) + 1.5))
    left = pd.Series(0.0, index=table.index)
    for column, color in colors.items():
        values = table[column].fillna(0)
        ax.barh(table.index, values, left=left, color=color, label=labels[column])
        left += values
    ax.invert_yaxis()
    ax.set_xlabel(xlabel)
    ax.set_title(title)
    ax.legend(loc="center left", bbox_to_anchor=(1.01, 0.5), frameon=False)
    fig.tight_layout()
    return fig


def dot_panels(table: pd.DataFrame, columns: dict[str, str], title: str) -> plt.Figure:
    """One small panel per column (label in `columns`), one dot per row of `table` (index = row label).

    Used in: notebooks/09_summary.ipynb
    """
    fig, axes = plt.subplots(1, len(columns), figsize=(3.2 * len(columns), 0.4 * len(table) + 1.5), sharey=True)
    for ax, (column, label) in zip(axes, columns.items()):
        ax.scatter(table[column], table.index, color=OKABE_ITO[0])
        ax.set_xlabel(label)
        ax.grid(axis="x", alpha=0.3)
    axes[0].invert_yaxis()
    fig.suptitle(title)
    fig.tight_layout()
    return fig


def split_gene_plot(annotations: dict[str, pd.DataFrame], projection: str) -> plt.Figure:
    """Draw a gene split across scaffolds: one row per annotation (label -> table of read_annotation; the last one
    must contain every exon), the pieces from 5' to 3', exons to scale, introns shortened to a fixed length.

    Used in: notebooks/11_utr_fix.ipynb
    """
    labels = list(annotations)
    complete = annotations[labels[-1]]
    pieces = sorted((n for n in complete.index if n.split("$")[0] == projection), key=lambda n: int(n.split("$")[1]))
    n_exons = sum(len(complete.loc[piece, "exons"]) for piece in pieces)
    total = sum(end - start for piece in pieces for start, end in complete.loc[piece, "exons"])
    intron = min(0.015, 0.4 / n_exons) * total
    fig, ax = plt.subplots(figsize=(11, 0.7 * len(labels) + 1.4))
    x = 0.0
    for number, piece in enumerate(pieces):
        forward = complete.loc[piece, "strand"] == "+"
        piece_start = x
        drawn = {row: [] for row in range(len(labels))}  # x range of each annotation's exons
        for start, end in sorted(complete.loc[piece, "exons"], reverse=not forward):
            for row, label in enumerate(labels):
                for column, color, height in [
                    ("exons", UTR_COLORS["UTR"], 0.24),
                    ("coding", UTR_COLORS["coding"], 0.5),
                ]:
                    for s, e in annotations[label].loc[piece, column]:
                        if s >= start and e <= end:
                            left = x + (s - start if forward else end - e)
                            ax.barh(row, e - s, left=left, height=height, color=color, zorder=2)
                            drawn[row] += [left, left + e - s]
            x += end - start + intron
        for row, ends in drawn.items():
            ax.plot([min(ends), max(ends)], [row, row], color="#999999", linewidth=1, zorder=1)
        name = f"${piece.split('$')[1]}: {complete.loc[piece, 'chrom']} ({complete.loc[piece, 'strand']})"
        ax.text(piece_start, -0.5 - 0.25 * (number % 3), name, fontsize=8, va="bottom")
        x += 0.05 * total
    ax.set_yticks(range(len(labels)), labels)
    ax.set_ylim(len(labels) - 0.5, -1.3)
    ax.set_xlabel("exon length (bp, to scale; introns shortened), 5' to 3'")
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.tick_params(axis="y", length=0)
    handles = [plt.Rectangle((0, 0), 1, 1, color=color) for color in UTR_COLORS.values()]
    ax.legend(handles, UTR_COLORS, loc="center left", bbox_to_anchor=(1.01, 0.5), frameon=False)
    ax.set_title(projection, loc="left")
    fig.tight_layout()
    return fig


def utr_length_plot(table: pd.DataFrame, title: str) -> plt.Figure:
    """UTR length in the query against the reference transcript (log scales; dashed line = same length), one panel
    per side; transcripts of one scaffold in grey, pieces of split genes in color.

    table: columns split, utr5, utr3, ref_utr5, ref_utr3. Transcripts without a UTR on that side are not shown.

    Used in: notebooks/11_utr_fix.ipynb
    """
    fig, axes = plt.subplots(1, 2, figsize=(9.5, 4.4))
    for ax, side in zip(axes, ["utr5", "utr3"]):
        shown = table[(table[side] > 0) & (table[f"ref_{side}"] > 0)]
        limits = [shown[[side, f"ref_{side}"]].min().min() / 1.5, shown[[side, f"ref_{side}"]].max().max() * 1.5]
        ax.plot(limits, limits, color="#999999", linewidth=1, linestyle="--", zorder=1)
        for split, color, label in [(False, "#999999", "one scaffold"), (True, OKABE_ITO[3], "split gene, patched")]:
            part = shown[shown["split"] == split]
            text = f"{label} (n = {len(part)})"
            ax.scatter(part[f"ref_{side}"], part[side], s=45, color=color, edgecolor="white", label=text, zorder=2)
        ax.set(xscale="log", yscale="log", xlim=limits, ylim=limits, title=f"{side[-1]}'UTR")
        ax.set(xlabel="reference transcript (bp)", ylabel="projection in the query (bp)")
        ax.legend(frameon=False, loc="upper left")
    fig.suptitle(title)
    fig.tight_layout()
    return fig


def save_figure(fig: plt.Figure, folder: Path, name: str) -> None:
    """Save a figure as .png (quick view) and .pdf (publication) in `folder` (created if needed).

    Used in: notebooks/09_summary.ipynb, notebooks/11_utr_fix.ipynb
    """
    folder.mkdir(parents=True, exist_ok=True)
    fig.savefig(folder / f"{name}.png", dpi=150, bbox_inches="tight")
    fig.savefig(folder / f"{name}.pdf", bbox_inches="tight")
