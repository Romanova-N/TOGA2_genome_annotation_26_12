"""Functions shared by more than one notebook or script.

Each function lists the notebooks and scripts that use it in a `Used in:` line.
Functions used by one step only belong in `src/nbNN_name.py`.
"""

import csv
import gzip
import hashlib
import random
import re
import subprocess
from pathlib import Path

import pandas as pd
import yaml

from src.paths import DATA_RAW, GENOME_SHEET, PARAMS_FILE

GFF_COLUMNS = ["seqid", "source", "type", "start", "end", "score", "strand", "phase", "attributes"]
LOWERCASE_LETTERS = [bytes([code]) for code in range(ord("a"), ord("z") + 1)]
N_RUN = re.compile(rb"[Nn]+")


def read_params() -> dict:
    """Read config/params.yaml.

    Used in: scripts/00_make_mock_data.py
    """
    with open(PARAMS_FILE) as handle:
        return yaml.safe_load(handle)


def read_genome_sheet() -> pd.DataFrame:
    """Read metadata/genomes.tsv (one row per genome, with its role).

    Used in: scripts/00_make_mock_data.py, workflows/Snakefile, notebooks/09_summary.ipynb
    """
    return pd.read_csv(GENOME_SHEET, sep="\t", dtype=str)


def genomes_with_role(genome_sheet: pd.DataFrame, role: str) -> list[str]:
    """Genome IDs whose role field (';'-separated) contains `role`, e.g. 'comparison' or 'reference_S2_S3'.

    Used in: scripts/00_make_mock_data.py, workflows/Snakefile, workflows/rules/08_annotation_qc.smk
    """
    has_role = genome_sheet["role"].str.split(";").apply(lambda roles: role in roles)
    return genome_sheet.loc[has_role, "genome_id"].tolist()


def raw_file(genome_id: str, suffix: str) -> Path:
    """The downloaded NCBI file of a genome ending in `suffix`, e.g. '_genomic.gff.gz'.

    Used in: scripts/00_make_mock_data.py, workflows/Snakefile, workflows/rules/08_annotation_qc.smk
    """
    matches = sorted((DATA_RAW / genome_id).glob(f"*{suffix}"))
    if len(matches) != 1:
        raise SystemExit(f"Expected one file *{suffix} in {DATA_RAW / genome_id}, found {len(matches)}")
    return matches[0]


def md5_of(path: Path) -> str:
    """md5 checksum of a file.

    Used in: scripts/00_make_mock_data.py, scripts/01_assembly_stats.py, scripts/02_fcs_gx_summary.py,
        scripts/04_prepare_genome.py, scripts/06_spliceai_support.py, scripts/08_prepare_proteome.py,
        scripts/08_qc_summary.py, scripts/10_ncbi_names.py
    """
    digest = hashlib.md5()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def run_command(command: str, log) -> str:
    """Run a shell command (bash, stops at the first failing part of a pipe) and return its standard output.

    The command and its error output go to the log. Stops the script if the command fails.

    Used in: scripts/00_make_mock_data.py, scripts/04_prepare_genome.py, scripts/06_check_spliceai_tracks.py
    """
    log.info("command: %s", command)
    result = subprocess.run(["bash", "-o", "pipefail", "-c", command], capture_output=True, text=True, check=False)
    if result.stderr.strip():
        log.info("stderr: %s", result.stderr.strip())
    if result.returncode != 0:
        raise RuntimeError(f"command failed (exit {result.returncode}): {command}")
    return result.stdout


def read_gff(path: Path) -> pd.DataFrame:
    """Read a GFF3 file (plain or .gz) into a table with the 9 GFF columns plus parsed attributes.

    Added columns: ID, Parent (first parent only), Name, gene_biotype, protein_id, and root = the ID of the
    top-level feature (usually the gene) each line belongs to. start and end are integers.

    Used in: scripts/00_make_mock_data.py, src/nb08_annotation_qc.py
    """
    gff = pd.read_csv(path, sep="\t", header=None, names=GFF_COLUMNS, dtype=str, quoting=csv.QUOTE_NONE, comment=None)
    gff = gff[~gff["seqid"].str.startswith("#") & gff["attributes"].notna()].copy()
    gff["start"] = gff["start"].astype(int)
    gff["end"] = gff["end"].astype(int)
    for key in ["ID", "Parent", "Name", "gene_biotype", "protein_id"]:
        gff[key] = gff["attributes"].str.extract(f"(?:^|;){key}=([^;]+)", expand=False)
    gff["Parent"] = gff["Parent"].str.split(",").str[0]

    parent_of = dict(gff.loc[gff["Parent"].notna(), ["ID", "Parent"]].drop_duplicates("ID").values)

    def find_root(feature_id):
        while feature_id in parent_of:
            feature_id = parent_of[feature_id]
        return feature_id

    gff["root"] = [
        find_root(parent) if isinstance(parent, str) else own_id for own_id, parent in zip(gff["ID"], gff["Parent"])
    ]
    return gff


def read_sequence_lengths(gff_path: Path) -> dict[str, int]:
    """Sequence lengths from the '##sequence-region' header lines of a GFF3 file (plain or .gz).

    Used in: scripts/00_make_mock_data.py
    """
    lengths = {}
    command = f"gzip -dcf {gff_path} | grep '^##sequence-region'"
    output = subprocess.run(["bash", "-c", command], capture_output=True, text=True, check=True).stdout
    for line in output.splitlines():
        _, seqid, _start, end = line.split()
        lengths[seqid] = int(end)
    return lengths


def write_gff(gff: pd.DataFrame, path: Path, sequence_lengths: dict[str, int] | None = None) -> None:
    """Write the 9 GFF columns of a table as GFF3, optionally with '##sequence-region' header lines.

    Used in: scripts/00_make_mock_data.py
    """
    with open(path, "w") as handle:
        handle.write("##gff-version 3\n")
        handle.writelines(
            f"##sequence-region {seqid} 1 {length}\n" for seqid, length in (sequence_lengths or {}).items()
        )
        gff[GFF_COLUMNS].to_csv(handle, sep="\t", header=False, index=False, quoting=csv.QUOTE_NONE)


def seeded_sample(items: list, n: int, seed: int) -> list:
    """Reproducible random sample of n items (all items if there are fewer), in sorted order.

    Used in: scripts/00_make_mock_data.py
    """
    items = sorted(items)
    if len(items) <= n:
        return items
    return sorted(random.Random(seed).sample(items, n))


def read_fasta_records(path: Path):
    """Yield (name, sequence) for each record of a FASTA file (plain or .gz); name = first word of the header,
    sequence as bytes with the original upper/lower case.

    Used in: scripts/01_assembly_stats.py, scripts/03_repeat_masking_summary.py, src/nb04_prepare_references.py,
        src/nb08_annotation_qc.py
    """
    opener = gzip.open if str(path).endswith(".gz") else open
    name, lines = None, []
    with opener(path, "rb") as handle:
        for line in handle:
            if line.startswith(b">"):
                if name is not None:
                    yield name, b"".join(lines)
                name, lines = line[1:].split()[0].decode(), []
            else:
                lines.append(line.rstrip())
    if name is not None:
        yield name, b"".join(lines)


def sequence_counts(sequence: bytes) -> dict:
    """Base counts of one sequence: length, N bases, G+C bases, A/C/G/T bases, soft-masked (lowercase, non-N)
    bases, and the lengths of its contigs (pieces between runs of N of any length).

    Used in: scripts/01_assembly_stats.py, scripts/03_repeat_masking_summary.py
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


def start_step_log(step_name: str, dataset: str):
    """Set up the two logs of a script run (RULES.md section 12): returns (logger, log path, report path).

    Files: logs/<dataset>/<step_name>_<YYYY-MM-DD_HHMM>.log and ..._report.md

    Used in: scripts/02_fcs_gx_summary.py, scripts/04_prepare_genome.py, scripts/06_check_spliceai_tracks.py,
        scripts/06_spliceai_support.py, scripts/08_prepare_proteome.py, scripts/08_qc_summary.py,
        scripts/10_ncbi_names.py
    """
    import logging
    import sys
    from datetime import datetime

    from src.paths import LOGS_DIR

    stamp = datetime.now().astimezone().strftime("%Y-%m-%d_%H%M")
    log_dir = LOGS_DIR / dataset
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / f"{step_name}_{stamp}.log"
    report_path = log_dir / f"{step_name}_{stamp}_report.md"
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(message)s",
        handlers=[logging.FileHandler(log_path), logging.StreamHandler(sys.stdout)],
        force=True,
    )
    log = logging.getLogger(step_name)
    log.info("command: %s", " ".join(sys.argv))
    return log, log_path, report_path


def write_step_report(report_path: Path, title: str, dataset: str, status: str, lines: list[str]) -> None:
    """Write the human-readable report; the status (OK/FAILED) is in the title line.

    Used in: scripts/02_fcs_gx_summary.py, scripts/04_prepare_genome.py, scripts/06_check_spliceai_tracks.py,
        scripts/06_spliceai_support.py, scripts/08_prepare_proteome.py, scripts/08_qc_summary.py,
        scripts/10_ncbi_names.py
    """
    with open(report_path, "w") as handle:
        handle.write(f"# {title} ({dataset} data) — {status}\n\n")
        if dataset == "mock":
            handle.write("Test data only: not for biological interpretation.\n\n")
        handle.write("\n".join(lines) + "\n")
