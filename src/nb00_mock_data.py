"""Functions for step 00: the small matched test dataset (mock data).

Used only by scripts/00_make_mock_data.py.
"""

from pathlib import Path

import pandas as pd


def count_genes_in_windows(gff: pd.DataFrame, lengths: dict[str, int], window_bp: int) -> pd.DataFrame:
    """Tile every sequence into windows of window_bp (from position 1; the incomplete last window is dropped)
    and count the protein-coding genes lying entirely inside each window.

    Sequences shorter than one window (e.g. the mitochondrion) give no windows.

    Used in: scripts/00_make_mock_data.py
    """
    genes = gff[(gff["type"] == "gene") & (gff["gene_biotype"] == "protein_coding")]
    rows = []
    for seqid, length in lengths.items():
        genes_here = genes[genes["seqid"] == seqid]
        for window_start in range(1, length - window_bp + 2, window_bp):
            window_end = window_start + window_bp - 1
            inside = (genes_here["start"] >= window_start) & (genes_here["end"] <= window_end)
            rows.append(
                {"seqid": seqid, "start": window_start, "end": window_end, "n_protein_coding_genes": int(inside.sum())}
            )
    return pd.DataFrame(rows)


def choose_median_window(windows: pd.DataFrame, seed: int) -> pd.Series:
    """The window whose gene count is closest to the median over all windows (ties: seeded random choice).

    Used in: scripts/00_make_mock_data.py
    """
    median = windows["n_protein_coding_genes"].median()
    distance = (windows["n_protein_coding_genes"] - median).abs()
    candidates = windows[distance == distance.min()]
    return candidates.sample(n=1, random_state=seed).iloc[0]


def region_name(seqid: str, start: int, end: int) -> str:
    """Name of a cut-out region, e.g. NC_143726.1_20000001_30000000.

    Used in: scripts/00_make_mock_data.py, subset_gff_to_region
    """
    return f"{seqid}_{start}_{end}"


def subset_gff_to_region(gff: pd.DataFrame, seqid: str, start: int, end: int) -> pd.DataFrame:
    """All GFF lines of features (genes, pseudogenes, ...) lying entirely inside seqid:start-end, with
    coordinates shifted to the cut-out region (region position 1 = start) and seqid renamed to region_name().

    Features crossing the region border are left out. The whole-chromosome 'region' line is left out.
    Coordinates written inside attributes (e.g. transl_except=(pos:...)) keep the chromosome positions.

    Used in: scripts/00_make_mock_data.py
    """
    top_level = gff[(gff["seqid"] == seqid) & gff["Parent"].isna() & (gff["type"] != "region")]
    inside = top_level[(top_level["start"] >= start) & (top_level["end"] <= end)]
    subset = gff[(gff["seqid"] == seqid) & gff["root"].isin(set(inside["ID"]))].copy()
    subset["start"] = subset["start"] - start + 1
    subset["end"] = subset["end"] - start + 1
    subset["seqid"] = region_name(seqid, start, end)
    return subset


PAF_COLUMNS = ["query", "query_length", "query_start", "query_end", "strand", "target", "target_length",
               "target_start", "target_end", "matches", "alignment_length", "mapping_quality"]  # fmt: skip


def read_paf(paf_path: Path) -> pd.DataFrame:
    """Read the 12 standard columns of a minimap2 PAF file.

    Used in: scripts/00_make_mock_data.py
    """
    return pd.read_csv(paf_path, sep="\t", header=None, usecols=range(12), names=PAF_COLUMNS)


def covered_bases(starts, ends) -> int:
    """Number of bases covered by a set of intervals (0-based, end-exclusive), overlaps counted once.

    Used in: scripts/00_make_mock_data.py, scaffold_coverage
    """
    covered = 0
    current_start, current_end = None, None
    for start, end in sorted(zip(starts, ends)):
        if current_end is None or start > current_end:
            if current_end is not None:
                covered += current_end - current_start
            current_start, current_end = start, end
        else:
            current_end = max(current_end, end)
    if current_end is not None:
        covered += current_end - current_start
    return covered


def scaffold_coverage(paf: pd.DataFrame, min_mapping_quality: int) -> pd.DataFrame:
    """Per target scaffold of a PAF table: its length, the number of its bases covered by alignments with
    mapping quality >= min_mapping_quality, and that number as a fraction of its length.

    The region is aligned TO the query assembly, so mapping quality says whether a piece of the region has one
    clear best place among all query scaffolds (aligned the other way round, repeats from the whole query look
    unique within the small region). Only scaffolds with at least one alignment are listed.

    Used in: scripts/00_make_mock_data.py
    """
    rows = []
    for scaffold, alignments in paf.groupby("target"):
        good = alignments[alignments["mapping_quality"] >= min_mapping_quality]
        covered = covered_bases(good["target_start"], good["target_end"])
        length = int(alignments["target_length"].iloc[0])
        rows.append({"scaffold": scaffold, "length": length, "aligned_bp_good_mapq": covered,
                     "aligned_fraction": covered / length, "n_alignments": len(alignments),
                     "n_alignments_good_mapq": len(good)})  # fmt: skip
    return pd.DataFrame(rows).sort_values("aligned_fraction", ascending=False)


def find_matching_region(
    gff: pd.DataFrame, symbols: set[str], max_span_bp: int
) -> tuple[str, int, int, pd.DataFrame, pd.DataFrame]:
    """Find the stretch of the second reference that holds most of the given gene symbols.

    Protein-coding genes with these symbols are located; the sequence holding the most distinct symbols is
    chosen, and on it the stretch (at most max_span_bp long) with the most matched genes.
    Returns: seqid, first gene start, last gene end, the matched genes in that stretch, all matched genes.

    Used in: scripts/00_make_mock_data.py
    """
    genes = gff[(gff["type"] == "gene") & (gff["gene_biotype"] == "protein_coding") & gff["Name"].isin(symbols)]
    symbols_per_sequence = genes.groupby("seqid")["Name"].nunique().sort_values(ascending=False)
    best_seqid = symbols_per_sequence.index[0]
    on_best = genes[genes["seqid"] == best_seqid].sort_values("start").reset_index(drop=True)

    # Two pointers over the genes sorted by start: largest group whose span stays within max_span_bp
    best_first, best_last = 0, 0
    first = 0
    for last in range(len(on_best)):
        while on_best.loc[last, "end"] - on_best.loc[first, "start"] > max_span_bp:
            first += 1
        if last - first > best_last - best_first:
            best_first, best_last = first, last
    in_stretch = on_best.loc[best_first:best_last]
    return best_seqid, int(in_stretch["start"].min()), int(in_stretch["end"].max()), in_stretch, genes
