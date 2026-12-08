"""Step 03 summary: soft-masked share before and after RepeatMasker, and the size of the RepeatModeler library.

Called by the workflow (rule repeat_masking_summary):
    python scripts/03_repeat_masking_summary.py --dataset mock --genome ID=original.fa [--genome ...]
        --interim-dir data/interim/mock --summary results/tables/mock/03_repeat_masking_summary.tsv
Outputs: the summary table; logs/<dataset>/03_repeat_masking_summary_<time>.log and _report.md
"""

import argparse
import logging
import sys
import traceback
from collections import Counter
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd  # noqa: E402

from src.common import read_fasta_records  # noqa: E402
from src.nb01_assembly_stats import sequence_counts  # noqa: E402
from src.paths import LOGS_DIR  # noqa: E402


def softmasked_percent(fasta: Path) -> float:
    """Lowercase (soft-masked) bases as % of non-N bases of a whole FASTA file."""
    lowercase = 0
    non_n = 0
    for _name, sequence in read_fasta_records(fasta):
        counts = sequence_counts(sequence)
        lowercase += counts["lowercase_bases"]
        non_n += counts["length"] - counts["n_bases"]
    return round(100 * lowercase / non_n, 2)


def library_classes(library: Path) -> Counter:
    """Number of RepeatModeler families per top-level class (header 'name#Class/Family', e.g. LINE, LTR, Unknown)."""
    classes = Counter()
    for name, _sequence in read_fasta_records(library):
        repeat_class = name.split("#", 1)[1] if "#" in name else "Unknown"
        classes[repeat_class.split("/")[0]] += 1
    return classes


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dataset", required=True, choices=["mock", "full"])
    parser.add_argument("--genome", action="append", required=True, help="GENOME_ID=original FASTA")
    parser.add_argument("--interim-dir", required=True, type=Path)
    parser.add_argument("--summary", required=True, type=Path)
    args = parser.parse_args()

    stamp = datetime.now().strftime("%Y-%m-%d_%H%M")
    log_dir = LOGS_DIR / args.dataset
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / f"03_repeat_masking_summary_{stamp}.log"
    report_path = log_dir / f"03_repeat_masking_summary_{stamp}_report.md"
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(message)s",
        handlers=[logging.FileHandler(log_path), logging.StreamHandler(sys.stdout)],
    )
    log = logging.getLogger("03_repeat_masking_summary")
    status = "FAILED"
    report = []
    try:
        log.info("command: %s", " ".join(sys.argv))
        rows = []
        for genome_argument in args.genome:
            genome_id, original = genome_argument.split("=", 1)
            library = args.interim_dir / f"03_{genome_id}_repeatmodeler" / f"{genome_id}-families.fa"
            masked = args.interim_dir / f"03_{genome_id}_softmasked.fa"
            classes = library_classes(library)
            row = {
                "genome_id": genome_id,
                "softmasked_percent_before": softmasked_percent(Path(original)),
                "softmasked_percent_after": softmasked_percent(masked),
                "library_families": sum(classes.values()),
                "library_families_by_class": "; ".join(f"{c}: {n}" for c, n in classes.most_common()),
            }
            log.info("%s", row)
            rows.append(row)
        summary = pd.DataFrame(rows)
        args.summary.parent.mkdir(parents=True, exist_ok=True)
        summary.to_csv(args.summary, sep="\t", index=False)
        report += [
            "## What was done\n",
            "RepeatModeler 2 built a de novo repeat library per genome; RepeatMasker soft-masked the genome with it",
            "(`-xsmall`: repeats lowercase, the rest uppercase, earlier masking replaced). Soft-masked % = lowercase",
            "bases as % of non-N bases, in the original and the newly masked genome.\n",
            "## Results\n",
            "| Genome | Soft-masked % before | after | Library families | Families by class |",
            "|---|---|---|---|---|",
        ]
        report += [
            f"| {r.genome_id} | {r.softmasked_percent_before} | {r.softmasked_percent_after} | {r.library_families} "
            f"| {r.library_families_by_class} |"
            for r in summary.itertuples()
        ]
        report += [
            "\n## Caveats\n",
            "- RepeatMasker's own summary per genome (repeat classes, bases masked): "
            f"`{args.interim_dir}/03_<genome_id>_repeatmasker.tbl`.",
            "\n## Output files\n",
            f"- `{args.summary}`",
            f"- `{args.interim_dir}/03_<genome_id>_softmasked.fa`, `_repeatmasker.out`, `_repeatmasker.tbl`",
        ]
        status = "OK"
    except Exception:
        log.error(traceback.format_exc())
        report.insert(0, f"**Failed.** See the full log: `{log_path}`.\n")
    finally:
        with open(report_path, "w") as handle:
            handle.write(f"# 03_repeat_masking ({args.dataset} data) — {status}\n\n")
            if args.dataset == "mock":
                handle.write("Test data only: not for biological interpretation.\n\n")
            handle.write("\n".join(report) + "\n")
        log.info("report: %s", report_path)
    if status != "OK":
        sys.exit(1)


if __name__ == "__main__":
    main()
