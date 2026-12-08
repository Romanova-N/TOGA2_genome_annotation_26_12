"""Functions for step 01: assembly statistics and masking check.

Used only by scripts/01_assembly_stats.py.
"""

import re

import pandas as pd

LOWERCASE_LETTERS = [bytes([code]) for code in range(ord("a"), ord("z") + 1)]
N_RUN = re.compile(rb"[Nn]+")


def sequence_counts(sequence: bytes) -> dict:
    """Base counts of one sequence: length, N bases, G+C bases, A/C/G/T bases, soft-masked (lowercase, non-N)
    bases, and the lengths of its contigs (pieces between runs of N of any length).

    Used in: scripts/01_assembly_stats.py
    """
    upper = sequence.upper()
    n_bases = upper.count(b"N")
    lowercase = sum(sequence.count(letter) for letter in LOWERCASE_LETTERS) - sequence.count(b"n")
    acgt = sum(upper.count(base) for base in (b"A", b"C", b"G", b"T"))
    contig_lengths = [len(piece) for piece in N_RUN.split(sequence) if piece]
    return {
        "length": len(sequence),
        "n_bases": n_bases,
        "gc_bases": upper.count(b"G") + upper.count(b"C"),
        "acgt_bases": acgt,
        "lowercase_bases": lowercase,
        "contig_lengths": contig_lengths,
    }


def n50(lengths: list[int]) -> int:
    """N50: the length L such that pieces of length >= L hold at least half of the total length.

    Used in: scripts/01_assembly_stats.py
    """
    total = sum(lengths)
    running = 0
    for length in sorted(lengths, reverse=True):
        running += length
        if running * 2 >= total:
            return length
    return 0


def assembly_summary(genome_id: str, per_sequence: pd.DataFrame, contig_lengths: list[int]) -> dict:
    """One row of assembly statistics from the per-sequence table and all contig lengths.

    Masking is given as % of non-N bases in lowercase (soft-masked), overall and as the spread over sequences
    >= 10 kb (shorter sequences give noisy fractions).

    Used in: scripts/01_assembly_stats.py
    """
    total = per_sequence["length"].sum()
    non_n = total - per_sequence["n_bases"].sum()
    long_sequences = per_sequence[per_sequence["length"] >= 10_000]
    return {
        "genome_id": genome_id,
        "n_sequences": len(per_sequence),
        "total_length": total,
        "sequence_n50": n50(per_sequence["length"].tolist()),
        "longest_sequence": per_sequence["length"].max(),
        "n_contigs": len(contig_lengths),
        "contig_n50": n50(contig_lengths),
        "n_percent": round(100 * per_sequence["n_bases"].sum() / total, 2),
        "gc_percent": round(100 * per_sequence["gc_bases"].sum() / per_sequence["acgt_bases"].sum(), 2),
        "softmasked_percent": round(100 * per_sequence["lowercase_bases"].sum() / non_n, 2),
        "n_sequences_without_lowercase": int((per_sequence["lowercase_bases"] == 0).sum()),
        "softmasked_percent_median_seq_10kb": round(100 * long_sequences["lowercase_fraction"].median(), 2),
        "softmasked_percent_p10_seq_10kb": round(100 * long_sequences["lowercase_fraction"].quantile(0.1), 2),
        "softmasked_percent_p90_seq_10kb": round(100 * long_sequences["lowercase_fraction"].quantile(0.9), 2),
    }
