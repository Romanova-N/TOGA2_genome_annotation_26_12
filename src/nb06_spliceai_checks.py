"""Functions for the step 06 SpliceAI checks.

TOGA2 reads the SpliceAI tracks with 'bigWigToWig ... | awk ...' in a shell without pipefail: if that fails, TOGA2
silently runs without SpliceAI (this happened in the first, Mac-based mock runs: docs/notes.md 2026-12-09).
Two checks make this visible:
1. before TOGA2: the tracks are read the way TOGA2 reads them, inside the TOGA2 container (scripts/06_check_spliceai_tracks.py)
2. after TOGA2: how many splice sites in TOGA2's exon table carry a SpliceAI probability (scripts/06_spliceai_support.py)

Used by scripts/06_check_spliceai_tracks.py and scripts/06_spliceai_support.py.
"""

from pathlib import Path

import pandas as pd

# TOGA2's own lower limit when reading the tracks (SPLICEAI_PROCESS_SCRIPT in cesar_wrapper_constants.py, v2.0.12)
TOGA2_READ_MIN_PROB = 0.001


def longest_sequences(sizes_path: Path, n_sequences: int) -> pd.DataFrame:
    """The n longest sequences of a sizes table (name, length; no header), longest first.

    Used in: scripts/06_check_spliceai_tracks.py
    """
    sizes = pd.read_csv(sizes_path, sep="\t", header=None, names=["name", "length"])
    return sizes.sort_values("length", ascending=False).head(n_sequences)


def read_toga2_style(wig_path: Path) -> dict[str, int]:
    """Read bigWigToWig output the way TOGA2's awk filter does and count what TOGA2 would get.

    TOGA2's filter: a line whose first word contains 'coordinates' starts a block (chrom=..., start=...); every other
    line is one position, kept if its first value is >= 0.001. Lines whose first word is not a number would reach
    TOGA2 as garbage (counted as 'unexpected_lines').
    Returns counts: blocks, positions, sites_read (>= 0.001), unexpected_lines, and the values in 'values'.

    Used in: scripts/06_check_spliceai_tracks.py
    """
    counts = {"blocks": 0, "positions": 0, "sites_read": 0, "unexpected_lines": 0}
    values = []
    with open(wig_path) as handle:
        for line in handle:
            words = line.split()
            if not words:
                continue
            if "coordinates" in words[0]:
                counts["blocks"] += 1
                continue
            counts["positions"] += 1
            try:
                value = float(words[0])
            except ValueError:
                counts["unexpected_lines"] += 1
                continue
            if value >= TOGA2_READ_MIN_PROB:
                counts["sites_read"] += 1
                values.append(value)
    counts["values"] = values
    return counts


def plain_wig_values(wig_path: Path, min_value: float) -> int:
    """Count positions with a value >= min_value in plain bigWigToWig output (wig or bedGraph lines; the value is the
    last word of a data line).

    Used in: scripts/06_check_spliceai_tracks.py
    """
    n_values = 0
    with open(wig_path) as handle:
        for line in handle:
            words = line.split()
            if not words or words[0] in ("fixedStep", "variableStep") or words[0].startswith("#"):
                continue
            if float(words[-1]) >= min_value:
                n_values += 1
    return n_values


def spliceai_support(exon_meta_path: Path) -> pd.DataFrame:
    """Per splice-site type, how many sites in TOGA2's exon table have a SpliceAI probability.

    Uses columns acceptor_support/acceptor_prob and donor_support/donor_prob of meta/exon_meta.tsv.gz; the first
    acceptor (FIRST_EXON) and the last donor (LAST_EXON) of a transcript are no splice sites and are left out.
    Returns one row per site type: sites, with probability > 0, with probability >= 0.5, and the support labels.

    Used in: scripts/06_spliceai_support.py
    """
    exons = pd.read_csv(exon_meta_path, sep="\t")
    rows = []
    for site, not_a_site in [("acceptor", "FIRST_EXON"), ("donor", "LAST_EXON")]:
        sites = exons[exons[f"{site}_support"] != not_a_site]
        probability = pd.to_numeric(sites[f"{site}_prob"], errors="coerce")
        labels = sites[f"{site}_support"].value_counts()
        rows.append(
            {
                "site": site,
                "sites": len(sites),
                "prob_above_0": int((probability > 0).sum()),
                "prob_at_least_0.5": int((probability >= 0.5).sum()),
                "support_labels": "; ".join(f"{label}={count}" for label, count in labels.items()),
            }
        )
    return pd.DataFrame(rows)
