"""Functions for step 04: genome files with tool-safe sequence names, and the matching annotation.

make_lastz_chains v2.0.9 cannot handle sequence names containing '.', which every NCBI accession has. All genomes
therefore get renamed copies ('.' -> '_'), used by every later step (chains, TOGA2), with a table to translate the
names back.

Used only by scripts/04_prepare_genome.py.
"""

import gzip
from pathlib import Path

from src.common import read_fasta_records


def safe_name(name: str) -> str:
    """Tool-safe sequence name: '.' replaced by '_' (e.g. NC_143726.1 -> NC_143726_1).

    Used in: scripts/04_prepare_genome.py
    """
    return name.replace(".", "_")


def write_renamed_fasta(fasta_in: Path, fasta_out: Path, line_length: int = 80) -> dict[str, str]:
    """Copy a FASTA file (plain or .gz) with safe names, keeping upper/lower case; return {original: new}.

    Stops if two names become identical after renaming.

    Used in: scripts/04_prepare_genome.py
    """
    names = {}
    with open(fasta_out, "w") as handle:
        for name, sequence in read_fasta_records(fasta_in):
            new_name = safe_name(name)
            if new_name in names.values():
                raise ValueError(f"two sequences get the same safe name: {new_name}")
            names[name] = new_name
            handle.write(f">{new_name}\n")
            text = sequence.decode()
            for start in range(0, len(text), line_length):
                handle.write(text[start : start + line_length] + "\n")
    return names


def write_renamed_gff(gff_in: Path, gff_out: Path, names: dict[str, str]) -> int:
    """Copy a GFF3 file (plain or .gz), renaming the sequence column and '##sequence-region' lines.

    Returns the number of feature lines whose sequence is not in `names` (they are dropped).

    Used in: scripts/04_prepare_genome.py
    """
    opener = gzip.open if str(gff_in).endswith(".gz") else open
    n_dropped = 0
    with opener(gff_in, "rt") as source, open(gff_out, "w") as target:
        for line in source:
            if line.startswith("##sequence-region"):
                _, seqid, rest = line.split(maxsplit=2)
                if seqid in names:
                    target.write(f"##sequence-region {names[seqid]} {rest}")
            elif line.startswith("#") or not line.strip():
                target.write(line)
            else:
                seqid, rest = line.split("\t", 1)
                if seqid in names:
                    target.write(f"{names[seqid]}\t{rest}")
                else:
                    n_dropped += 1
    return n_dropped
