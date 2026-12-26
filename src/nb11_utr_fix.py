"""Functions of step 11: the TOGA2 patch that adds UTRs to genes split across scaffolds (check in notebook 11,
applied to finished runs by scripts/11_patch_utrs.py)."""

import gzip
import shutil
import subprocess
from pathlib import Path

import pandas as pd

from src.paths import DATA_INTERIM, PROJECT_DIR

MOCK = DATA_INTERIM / "mock"
QUERY = "crhom_ASM3850303v1"
IMAGE = PROJECT_DIR / "tools" / "images" / "toga2.sif"
ORIGINAL = "/opt/TOGA2/src/rust/target/release/utr_projector"  # inside the TOGA2 image
BED2GTF = "/opt/TOGA2/bed2gtf/target/release/bed2gtf"  # inside the TOGA2 image
PATCHED = MOCK / "11_utr_fix" / "utr_projector_patched"


def in_toga2_image(image: Path, command: list) -> str:
    """Run a command in the TOGA2 image with the project folder bound; return its error output (the tools log
    there). Stops with the end of that output if the command fails.

    Works on Linux with Apptainer, and on the Mac through `limactl shell` (the VM must be running).

    Used in: run_utr_step, utr_step, toga2_gtf
    """
    full = [] if shutil.which("apptainer") else ["limactl", "shell", "apptainer"]
    full += ["apptainer", "exec", "--cleanenv", "--env", "PYTHONNOUSERSITE=1", "--bind", PROJECT_DIR, image]
    result = subprocess.run([str(part) for part in full + command], capture_output=True, text=True, check=False)
    if result.returncode != 0:
        # a negative code is the signal that stopped it, e.g. -9 when SLURM kills it for using too much memory
        raise RuntimeError(
            f"{Path(str(command[0])).name} failed with exit code {result.returncode}\n"
            f"error output (end):\n{result.stderr[-2000:]}\nstandard output (end):\n{result.stdout[-2000:]}"
        )
    return result.stderr


def run_utr_step(
    program,
    reference: str,
    bed_out: Path,
    bed_in: Path | None = None,
    exon_meta: Path | None = None,
    limits=(3000, 2.5),
) -> None:
    """Run TOGA2's UTR step on the mock data of `reference`, with the options TOGA2 uses.

    program: ORIGINAL or PATCHED. bed_in / exon_meta: changed inputs (default: the ones of the step 06 mock run).
    limits: maximal length of a projected UTR exon (bp; times the reference exon).

    Used in: notebooks/11_utr_fix.ipynb
    """
    toga2_run = MOCK / f"06_{reference}_toga2"
    command = [program, "-q", bed_in or toga2_run / "query_annotation.bed"]
    command += ["-r", MOCK / f"04_{reference}_toga2_input" / "toga.transcripts.bed"]
    command += ["-c", MOCK / f"05_{reference}_vs_{QUERY}.chain.gz"]
    command += ["-e", exon_meta or toga2_run / "meta" / "exon_meta.tsv.gz"]
    command += ["-a", limits[0], "-R", limits[1], "--deduce-adjacent-regions", "-o", bed_out]
    in_toga2_image(IMAGE, command)


def utr_step(image: Path, program, files: dict, settings: dict, bed_out: Path) -> str:
    """TOGA2's UTR step as TOGA2 2.0.12 calls it (annotate_utrs), with the settings TOGA2 saved for the run.

    files: query_bed (the run's query_annotation.bed), reference_bed, chains, exon_meta.
    settings: the run's saved arguments (logs/project_args_*.yaml, section 'parameters').
    Returns the program's log output.

    Used in: scripts/11_patch_utrs.py
    """
    command = [program, "-q", files["query_bed"], "-r", files["reference_bed"], "-c", files["chains"]]
    command += ["-o", bed_out, "-e", files["exon_meta"]]
    command += ["-a", settings["utr_abs_threshold"], "-R", settings["utr_rel_threshold"]]
    if settings["no_utr_boundary_extrapolation"]:
        command.append("--no-extrapolation")
    if not settings["no_adjacent_utr_extra"]:
        command.append(
            "--fixed-adjacent-regions" if settings["fixed_adjacent_utr_extra"] else "--deduce-adjacent-regions"
        )
    return in_toga2_image(image, command)


def toga2_gtf(image: Path, bed: Path, query_genes: Path, project_name: str, gtf_out: Path) -> str:
    """TOGA2's GTF conversion as TOGA2 2.0.12 runs it (create_gtf): a provisional isoform table from
    query_genes.tsv, then bed2gtf, then gzip -5. gtf_out ends in .gtf.gz; the isoform table is written next to it.
    Returns the tools' log output.

    Used in: scripts/11_patch_utrs.py
    """
    isoforms = gtf_out.parent / f"{gtf_out.name.removesuffix('.gtf.gz')}.genes_for_gtf.tsv"
    plain = gtf_out.parent / gtf_out.name.removesuffix(".gz")
    arguments = [str(query_genes), str(bed), str(isoforms), "-ln", project_name]
    mapper = (
        "import sys; sys.path.insert(0, '/opt/TOGA2/src/python'); "
        "from modules.isoforms_for_gtf import ProvisionalIsoformMapper; "
        f"ProvisionalIsoformMapper({arguments!r}, standalone_mode=False)"
    )
    log = in_toga2_image(image, ["python", "-c", mapper])
    log += in_toga2_image(image, [BED2GTF, "-b", bed, "-i", isoforms, "-o", plain])
    log += in_toga2_image(image, ["gzip", "-5", "-f", plain])
    return log


def read_lines(path: Path) -> list[str]:
    """Return the lines of a text file (.gz or plain), sorted: the UTR step writes them in random order.

    Used in: notebooks/11_utr_fix.ipynb, scripts/11_patch_utrs.py
    """
    opener = gzip.open if str(path).endswith(".gz") else open
    with opener(path, "rt") as handle:
        return sorted(line.rstrip("\n") for line in handle)


def read_annotation(path: Path) -> pd.DataFrame:
    """Read a BED12 annotation: one row per transcript or piece, with its exons, coding blocks and UTR lengths.

    In BED12 the coding part is thickStart-thickEnd; the exon bases outside it are UTR. The strand decides which
    side is the 5'UTR. `transcript` = transcript#gene, the name of the reference transcript.

    Used in: notebooks/11_utr_fix.ipynb, scripts/11_patch_utrs.py
    """
    rows = []
    for line in read_lines(path):
        fields = line.split("\t")
        start, cds_start, cds_end = int(fields[1]), int(fields[6]), int(fields[7])
        sizes = [int(size) for size in fields[10].strip(",").split(",")]
        offsets = [int(offset) for offset in fields[11].strip(",").split(",")]
        exons = [(start + offset, start + offset + size) for size, offset in zip(sizes, offsets)]
        coding = [(max(s, cds_start), min(e, cds_end)) for s, e in exons if s < cds_end and e > cds_start]
        left = sum(min(e, cds_start) - s for s, e in exons if s < cds_start)
        right = sum(e - max(s, cds_end) for s, e in exons if e > cds_end)
        utr5, utr3 = (left, right) if fields[5] == "+" else (right, left)
        rows.append(
            {
                "name": fields[3],
                "transcript": "#".join(fields[3].split("#")[:2]),
                "split": "$" in fields[3],
                "chrom": fields[0],
                "strand": fields[5],
                "exons": exons,
                "coding": coding,
                "utr5": utr5,
                "utr3": utr3,
            }
        )
    return pd.DataFrame(rows).set_index("name")


def split_piece_table(before: pd.DataFrame, after: pd.DataFrame, reference: pd.DataFrame) -> pd.DataFrame:
    """One row per piece of a split gene: position (first / middle / last), UTR lengths before and after the patch,
    in the reference transcript, and the expected ones (5' only on the first piece, 3' only on the last piece).

    TOGA2 numbers the pieces in transcript order, so $1 is the first piece and the highest number the last one.

    Used in: notebooks/11_utr_fix.ipynb, scripts/11_patch_utrs.py
    """
    table = after.loc[after["split"], ["transcript", "chrom", "strand", "utr5", "utr3"]].copy()
    names = table.index.to_series()
    number = names.str.extract(r"\$(\d+)")[0].astype(int)
    n_pieces = number.groupby(names.str.split("$").str[0]).transform("max")
    table["piece"] = "middle"
    table.loc[number == 1, "piece"] = "first"
    table.loc[number == n_pieces, "piece"] = "last"
    table[["before_utr5", "before_utr3"]] = before.loc[table.index, ["utr5", "utr3"]]
    in_reference = reference.set_index("transcript").loc[table["transcript"], ["utr5", "utr3"]]
    table["ref_utr5"], table["ref_utr3"] = in_reference["utr5"].to_numpy(), in_reference["utr3"].to_numpy()
    table["expect_utr5"] = (table["piece"] == "first") & (table["ref_utr5"] > 0)
    table["expect_utr3"] = (table["piece"] == "last") & (table["ref_utr3"] > 0)
    table["as_expected"] = ((table["utr5"] > 0) == table["expect_utr5"]) & ((table["utr3"] > 0) == table["expect_utr3"])
    return table


def write_changed_input(lines_in: list[str], path: Path, change) -> Path:
    """Write a changed copy of an input file: `change` gets the fields of each line and returns a list of lines
    (each a list of fields; empty list = line removed). Returns `path`.

    Used in: notebooks/11_utr_fix.ipynb
    """
    changed = [new for line in lines_in for new in change(line.split("\t"))]
    path.write_text("".join("\t".join(fields) + "\n" for fields in changed))
    return path


def gtf_utr_transcripts(path: Path) -> set[str]:
    """Return the names of the transcripts with a UTR in a TOGA2 GTF.

    The GTF has no UTR lines: a UTR is the part of the exons outside the CDS and the start/stop codons.

    Used in: notebooks/11_utr_fix.ipynb
    """
    rows = [line.split("\t") for line in read_lines(path) if not line.startswith("#")]
    gtf = pd.DataFrame([[r[2], int(r[3]), int(r[4]), r[8]] for r in rows], columns=["feature", "start", "end", "info"])
    gtf["transcript"] = gtf["info"].str.extract(r'transcript_id "([^"]+)"')[0]
    exons = gtf[gtf["feature"] == "exon"].groupby("transcript").agg(start=("start", "min"), end=("end", "max"))
    is_coding = gtf["feature"].isin(["CDS", "start_codon", "stop_codon"])
    coding = gtf[is_coding].groupby("transcript").agg(start=("start", "min"), end=("end", "max"))
    coding = coding.loc[exons.index]
    return set(exons.index[(exons["start"] < coding["start"]) | (exons["end"] > coding["end"])])
