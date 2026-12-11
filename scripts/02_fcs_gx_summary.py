"""Step 02: summary of the FCS-GX contamination report of the query assembly (report only; nothing is removed).

Called by the workflow (rule fcs_gx_summary):
    python scripts/02_fcs_gx_summary.py --dataset full --report X.fcs_gx_report.txt
        --out results/tables/full/02_fcs_gx_hits.tsv
The hits table is the FCS-GX report as a plain table; the step report counts sequences and bases per action
(EXCLUDE, TRIM, FIX, REVIEW, ...) and per taxonomic division. Which actions to apply is the owner's decision.
"""

import argparse
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

from src.common import md5_of, start_step_log, write_step_report


def read_fcs_gx_report(path: Path) -> pd.DataFrame:
    """Read an FCS-GX report: the line starting with '#seq_id' is the header, other '#' lines are metadata."""
    header = None
    rows = []
    with open(path) as handle:
        for line in handle:
            line = line.rstrip("\n")
            if line.startswith("#seq_id"):
                header = line.lstrip("#").split("\t")
            elif line and not line.startswith("#"):
                rows.append(line.split("\t"))
    if header is None:
        raise ValueError(f"no '#seq_id' header line in {path}: not an FCS-GX report?")
    table = pd.DataFrame(rows, columns=header)
    for column in ["start_pos", "end_pos", "seq_len"]:
        table[column] = table[column].astype(int)
    table["hit_length"] = table["end_pos"] - table["start_pos"] + 1
    return table


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dataset", required=True, choices=["mock", "full"])
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()

    log, log_path, report_path = start_step_log("02_fcs_gx_summary", args.dataset)
    report = []
    status = "FAILED"
    try:
        log.info("input %s md5 %s", args.report, md5_of(args.report))
        hits = read_fcs_gx_report(args.report)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        hits.to_csv(args.out, sep="\t", index=False)
        log.info("output %s md5 %s", args.out, md5_of(args.out))
        report += ["## What was done\n", f"- {len(hits)} FCS-GX hits in {hits['seq_id'].nunique()} sequences."]
        if len(hits):
            by_action = hits.groupby("action").agg(sequences=("seq_id", "nunique"), bases=("hit_length", "sum"))
            by_division = hits.groupby(["action", "div"]).agg(
                sequences=("seq_id", "nunique"), bases=("hit_length", "sum")
            )
            report += [
                "\n## Hits per action\n",
                by_action.reset_index().to_markdown(index=False),
                "\n## Hits per action and taxonomic division\n",
                by_division.reset_index().to_markdown(index=False),
            ]
        report += [
            "\nNothing was removed. Which actions to apply is decided by the owner after review.",
            "\n## Output files\n",
            f"- `{args.out}`",
        ]
        status = "OK"
    except Exception:
        log.error(traceback.format_exc())
        report.insert(0, f"**Failed.** See the full log: `{log_path}`.\n")
    finally:
        write_step_report(report_path, "02_fcs_gx_summary", args.dataset, status, report)
    if status != "OK":
        sys.exit(1)


if __name__ == "__main__":
    main()
