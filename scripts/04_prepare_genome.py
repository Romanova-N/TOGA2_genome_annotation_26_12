"""Step 04: genome in 2bit format with tool-safe sequence names ('.' -> '_'), the name table, and (for references)
the GFF3 annotation with the same names.

Called by the workflow (rule prepare_genome):
    python scripts/04_prepare_genome.py --dataset mock --genome-id ID --fasta in.fa [--gff in.gff]
        --out-2bit ID.2bit --out-names ID_sequence_names.tsv [--out-gff ID_annotation.gff]
        [--fatotwobit "<container prefix> faToTwoBit"]
2bit version 0 (plain faToTwoBit; genomes < 4 Gb fit), readable by every tool used here.
Soft-masking (lowercase) is kept in the 2bit file.
"""

import argparse
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

from src.common import md5_of, run_command, start_step_log, write_step_report
from src.nb04_prepare_references import write_renamed_fasta, write_renamed_gff


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dataset", required=True, choices=["mock", "full"])
    parser.add_argument("--genome-id", required=True)
    parser.add_argument("--fasta", required=True, type=Path)
    parser.add_argument("--gff", type=Path)
    parser.add_argument("--out-2bit", required=True, type=Path)
    parser.add_argument("--out-names", required=True, type=Path)
    parser.add_argument("--out-gff", type=Path)
    parser.add_argument(
        "--fatotwobit", default="faToTwoBit", help="command that runs faToTwoBit (the workflow: in a container)"
    )
    args = parser.parse_args()

    log, log_path, report_path = start_step_log(f"04_prepare_genome_{args.genome_id}", args.dataset)
    report = []
    status = "FAILED"
    try:
        log.info("input %s md5 %s", args.fasta, md5_of(args.fasta))
        renamed_fasta = args.out_2bit.with_suffix(".renamed.fa")
        names = write_renamed_fasta(args.fasta, renamed_fasta)
        run_command(f"{args.fatotwobit} {renamed_fasta} {args.out_2bit}", log)
        renamed_fasta.unlink()
        table = pd.DataFrame({"original_name": list(names), "safe_name": list(names.values())})
        table.to_csv(args.out_names, sep="\t", index=False)
        n_changed = int((table["original_name"] != table["safe_name"]).sum())
        report += [
            "## What was done\n",
            (
                f"- {args.genome_id}: {len(names)} sequences; {n_changed} names changed ('.' -> '_'); 2bit version 0 "
                "(soft-masking kept)."
            ),
        ]
        if args.gff:
            log.info("input %s md5 %s", args.gff, md5_of(args.gff))
            n_dropped = write_renamed_gff(args.gff, args.out_gff, names)
            report.append(
                f"- Annotation renamed the same way; {n_dropped} feature lines on sequences not in the genome."
            )
        outputs = [args.out_2bit, args.out_names] + ([args.out_gff] if args.gff else [])
        for path in outputs:
            log.info("output %s md5 %s", path, md5_of(path))
        report += ["\n## Output files\n"] + [f"- `{path}`" for path in outputs]
        status = "OK"
    except Exception:
        log.error(traceback.format_exc())
        report.insert(0, f"**Failed.** See the full log: `{log_path}`.\n")
    finally:
        write_step_report(report_path, f"04_prepare_genome {args.genome_id}", args.dataset, status, report)
    if status != "OK":
        sys.exit(1)


if __name__ == "__main__":
    main()
