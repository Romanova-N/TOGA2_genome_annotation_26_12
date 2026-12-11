"""Step 06, after a TOGA2 run: did TOGA2 use the SpliceAI predictions? Counts the splice sites in TOGA2's exon table
(meta/exon_meta.tsv.gz) that carry a SpliceAI probability. Zero sites means TOGA2 ran without SpliceAI data.
Never stops the workflow: the answer is in the table and at the top of the report.

Called by the workflow (rule toga2_spliceai_support):
    python scripts/06_spliceai_support.py --dataset mock --reference ID --exon-meta <run>/meta/exon_meta.tsv.gz
        --out-table results/tables/mock/06_ID_spliceai_support.tsv
"""

import argparse
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.common import md5_of, start_step_log, write_step_report
from src.nb06_spliceai_checks import spliceai_support


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dataset", required=True, choices=["mock", "full"])
    parser.add_argument("--reference", required=True)
    parser.add_argument("--exon-meta", required=True, type=Path)
    parser.add_argument("--out-table", required=True, type=Path)
    args = parser.parse_args()

    log, log_path, report_path = start_step_log(f"06_spliceai_support_{args.reference}", args.dataset)
    report = []
    status = "FAILED"
    try:
        log.info("input %s md5 %s", args.exon_meta, md5_of(args.exon_meta))
        table = spliceai_support(args.exon_meta)
        args.out_table.parent.mkdir(parents=True, exist_ok=True)
        table.to_csv(args.out_table, sep="\t", index=False)
        log.info("\n%s", table.to_string(index=False))
        used = int(table["prob_above_0"].sum()) > 0
        verdict = (
            "**SpliceAI was used**: splice sites with a SpliceAI probability were found."
            if used
            else "**TOGA2 did NOT use SpliceAI**: no splice site has a SpliceAI probability (check the step 06 "
            "SpliceAI track report and the TOGA2 log)."
        )
        report += [
            verdict,
            "\n## What was done\n",
            (
                f"- TOGA2 run with {args.reference}: splice sites in `{args.exon_meta}` (first acceptor and last donor "
                "of each transcript left out), counted by SpliceAI probability."
            ),
            "\n## Numbers\n",
            "| site | sites | probability > 0 | probability >= 0.5 | TOGA2 labels |",
            "|---|---|---|---|---|",
        ]
        for row in table.itertuples(index=False):
            report.append(f"| {row[0]} | {row[1]} | {row[2]} | {row[3]} | {row[4]} |")
        report += ["\n## Output files\n", f"- `{args.out_table}`"]
        status = "OK" if used else "OK (SpliceAI NOT used)"
    except Exception:
        log.error(traceback.format_exc())
        report.insert(0, f"**Failed.** See the full log: `{log_path}`.\n")
    finally:
        write_step_report(report_path, f"06_spliceai_support {args.reference}", args.dataset, status, report)
    if status == "FAILED":
        sys.exit(1)


if __name__ == "__main__":
    main()
