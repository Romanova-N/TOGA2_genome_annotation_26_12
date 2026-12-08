"""Step 01: assembly statistics and masking check (soft-masked = lowercase bases) for several genomes.

Called by the workflow (rule step01_assembly_stats); can also be run by hand:
    python scripts/01_assembly_stats.py --dataset mock --genome crhom_ASM3850303v1=path/to.fa [--genome ...]
        --summary results/tables/mock/01_assembly_stats.tsv --per-sequence-dir data/interim/mock
Outputs: the summary table (one row per genome), 01_<genome_id>_masking_per_sequence.tsv per genome,
logs/<dataset>/01_assembly_stats_<time>.log and _report.md
"""

import argparse
import logging
import sys
import traceback
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd  # noqa: E402

from src.common import md5_of, read_fasta_records  # noqa: E402
from src.nb01_assembly_stats import assembly_summary, sequence_counts  # noqa: E402
from src.paths import LOGS_DIR  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dataset", required=True, choices=["mock", "full"])
    parser.add_argument("--genome", action="append", required=True, help="GENOME_ID=FASTA (plain or .gz)")
    parser.add_argument("--summary", required=True, type=Path)
    parser.add_argument("--per-sequence-dir", required=True, type=Path)
    args = parser.parse_args()

    stamp = datetime.now().strftime("%Y-%m-%d_%H%M")
    log_dir = LOGS_DIR / args.dataset
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / f"01_assembly_stats_{stamp}.log"
    report_path = log_dir / f"01_assembly_stats_{stamp}_report.md"
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(message)s",
        handlers=[logging.FileHandler(log_path), logging.StreamHandler(sys.stdout)],
    )
    log = logging.getLogger("01_assembly_stats")
    report = []
    status = "FAILED"
    try:
        summary = assembly_stats(args, log)
        report += summary_report(summary, args)
        status = "OK"
    except Exception:
        log.error(traceback.format_exc())
        report.insert(0, f"**Failed.** See the full log: `{log_path}`.\n")
    finally:
        with open(report_path, "w") as handle:
            handle.write(f"# 01_assembly_stats ({args.dataset} data) — {status}\n\n")
            if args.dataset == "mock":
                handle.write("Test data only: not for biological interpretation.\n\n")
            handle.write("\n".join(report) + "\n")
        log.info("report: %s", report_path)
    if status != "OK":
        sys.exit(1)


def assembly_stats(args, log) -> pd.DataFrame:
    log.info("command: %s", " ".join(sys.argv))
    args.per_sequence_dir.mkdir(parents=True, exist_ok=True)
    args.summary.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    for genome_argument in args.genome:
        genome_id, fasta = genome_argument.split("=", 1)
        fasta = Path(fasta)
        log.info("%s: %s (md5 %s)", genome_id, fasta, md5_of(fasta))
        per_sequence_rows = []
        all_contig_lengths = []
        for name, sequence in read_fasta_records(fasta):
            counts = sequence_counts(sequence)
            all_contig_lengths += counts.pop("contig_lengths")
            per_sequence_rows.append({"sequence": name, **counts})
        per_sequence = pd.DataFrame(per_sequence_rows)
        non_n = (per_sequence["length"] - per_sequence["n_bases"]).clip(lower=1)
        per_sequence["lowercase_fraction"] = per_sequence["lowercase_bases"] / non_n
        per_sequence_path = args.per_sequence_dir / f"01_{genome_id}_masking_per_sequence.tsv"
        per_sequence.to_csv(per_sequence_path, sep="\t", index=False)
        row = assembly_summary(genome_id, per_sequence, all_contig_lengths)
        log.info("%s: %s", genome_id, row)
        rows.append(row)
    summary = pd.DataFrame(rows)
    summary.to_csv(args.summary, sep="\t", index=False)
    log.info("written: %s", args.summary)
    return summary


def summary_report(summary: pd.DataFrame, args) -> list[str]:
    lines = [
        "## What was done\n",
        "Per genome: sequence and contig counts and N50 (contigs = pieces between runs of N of any length),",
        "GC, and soft-masking = lowercase bases as % of non-N bases (overall and spread over sequences >= 10 kb).\n",
        "## Results\n",
        "| Genome | Sequences | Total (Mb) | Sequence N50 (kb) | Contig N50 (kb) | N % | GC % | Soft-masked % "
        "| Sequences without lowercase | Soft-masked % per sequence >= 10 kb: p10 / median / p90 |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for row in summary.itertuples():
        lines.append(
            f"| {row.genome_id} | {row.n_sequences} | {row.total_length / 1e6:.1f} | {row.sequence_n50 / 1e3:.0f} "
            f"| {row.contig_n50 / 1e3:.0f} | {row.n_percent} | {row.gc_percent} | {row.softmasked_percent} "
            f"| {row.n_sequences_without_lowercase} | {row.softmasked_percent_p10_seq_10kb} / "
            f"{row.softmasked_percent_median_seq_10kb} / {row.softmasked_percent_p90_seq_10kb} |"
        )
    lines += [
        "\n## Caveats\n",
        "- Lowercase shows that a base was masked, not by which method (RepeatMasker, WindowMasker, ...).",
        "\n## Output files\n",
        f"- `{args.summary}`",
        f"- `{args.per_sequence_dir}/01_<genome_id>_masking_per_sequence.tsv`",
    ]
    return lines


if __name__ == "__main__":
    main()
