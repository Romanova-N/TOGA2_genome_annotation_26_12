"""Step 06, before the TOGA2 runs: can TOGA2 read the SpliceAI tracks? For each of the 4 tracks, the longest query
sequences are read twice inside the TOGA2 container:
  1. exactly as TOGA2 reads them ('bigWigToWig -bed=<sequences> -header', parsed like TOGA2's awk filter)
  2. with plain 'bigWigToWig -chrom=<sequence>' (shows whether the predictions themselves are there)
TOGA2 hides failures of (1) and then runs without SpliceAI, so this check makes them visible.
With --stop-if-unreadable (the workflow sets it for the full data) the step fails when TOGA2 could not read any track;
otherwise the result is only reported. With --skip (run mode no_spliceai_check) nothing is read: the table and the
report only say "not checked".

Called by the workflow (rule toga2_spliceai_check):
    python scripts/06_check_spliceai_tracks.py --dataset mock --spliceai-dir <dir with the 4 .bw> --sizes <sizes.tsv>
        --n-sequences 5 --min-prob 0.5 --bigwigtowig "<container prefix> bigWigToWig" --out-table <tsv> [--skip]
"""

import argparse
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

from src.common import run_command, start_step_log, write_step_report
from src.nb06_spliceai_checks import longest_sequences, plain_wig_values, read_toga2_style

TRACKS = ["spliceAiDonorPlus", "spliceAiDonorMinus", "spliceAiAcceptorPlus", "spliceAiAcceptorMinus"]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dataset", required=True, choices=["mock", "full"])
    parser.add_argument("--spliceai-dir", required=True, type=Path)
    parser.add_argument("--sizes", required=True, type=Path, help="query sequence sizes (name, length)")
    parser.add_argument("--n-sequences", required=True, type=int)
    parser.add_argument(
        "--min-prob",
        required=True,
        type=float,
        help="count sites with probability >= this (report only; TOGA2's --min_splice_prob, default 0.02, stays)",
    )
    parser.add_argument("--bigwigtowig", required=True, help="command that runs bigWigToWig (in the TOGA2 container)")
    parser.add_argument("--out-table", required=True, type=Path)
    parser.add_argument("--stop-if-unreadable", action="store_true")
    parser.add_argument("--skip", action="store_true", help="run mode no_spliceai_check: write 'not checked' only")
    args = parser.parse_args()

    log, log_path, report_path = start_step_log("06_check_spliceai_tracks", args.dataset)
    report = []
    status = "FAILED"
    readable = False
    if args.skip:
        pd.DataFrame({"track": TRACKS, "toga2_read": "not checked (mode no_spliceai_check)"}).to_csv(
            args.out_table, sep="\t", index=False
        )
        report = [
            (
                "**Not checked** (run mode no_spliceai_check): TOGA2 runs without knowing whether it can read the SpliceAI "
                "tracks."
            ),
            "\n## Output files\n",
            f"- `{args.out_table}`",
        ]
        write_step_report(report_path, "06_check_spliceai_tracks", args.dataset, "SKIPPED", report)
        return
    try:
        work = args.out_table.with_suffix(".tmp")
        work.mkdir(parents=True, exist_ok=True)
        sequences = longest_sequences(args.sizes, args.n_sequences)
        bed = work / "sequences.bed"
        with open(bed, "w") as handle:
            handle.writelines(f"{row.name}\t0\t{row.length}\n" for row in sequences.itertuples(index=False))
        rows = []
        for track in TRACKS:
            bigwig = (args.spliceai_dir / f"{track}.bw").resolve()
            row = {"track": track, "sequences": len(sequences), "bp": int(sequences["length"].sum())}
            # 1. the way TOGA2 reads it
            toga2_wig = work / f"{track}.toga2.wig"
            try:
                run_command(f"{args.bigwigtowig} -bed={bed.resolve()} -header {bigwig} {toga2_wig.resolve()}", log)
                counts = read_toga2_style(toga2_wig)
                row["toga2_read"] = "OK"
                row["toga2_sites_read"] = counts["sites_read"]
                row[f"toga2_sites_at_least_{args.min_prob}"] = sum(v >= args.min_prob for v in counts["values"])
                row["toga2_unexpected_lines"] = counts["unexpected_lines"]
            except RuntimeError:
                row["toga2_read"] = "FAILED (see log)"
            # 2. plain read, one sequence at a time
            n_plain = 0
            for name in sequences["name"]:
                plain_wig = work / f"{track}.plain.wig"
                run_command(f"{args.bigwigtowig} -chrom={name} {bigwig} {plain_wig.resolve()}", log)
                n_plain += plain_wig_values(plain_wig, args.min_prob)
            row[f"plain_sites_at_least_{args.min_prob}"] = n_plain
            rows.append(row)
            log.info("%s", row)
        for path in work.iterdir():
            path.unlink()
        work.rmdir()
        table = pd.DataFrame(rows)
        table.to_csv(args.out_table, sep="\t", index=False)
        readable = bool(
            (table["toga2_read"] == "OK").all()
            and (table.get(f"toga2_sites_at_least_{args.min_prob}", pd.Series([0])) > 0).all()
        )
        predictions_present = bool((table[f"plain_sites_at_least_{args.min_prob}"] > 0).all())
        if readable:
            verdict = (
                "**TOGA2 can read the SpliceAI tracks**: its own read command returns splice sites on every track."
            )
        else:
            verdict = (
                "**TOGA2 CANNOT read the SpliceAI tracks**: its read command ('bigWigToWig -bed=... -header') fails or "
                "returns no sites, so TOGA2 would run WITHOUT SpliceAI. "
                + (
                    "The predictions themselves are fine (plain read finds sites): the problem is TOGA2's bigWigToWig "
                    "(see the log for its error message)."
                    if predictions_present
                    else "The plain read finds no sites either: check the SpliceAI step."
                )
            )
        report += [
            verdict,
            "\n## What was done\n",
            (
                f"- The {len(sequences)} longest query sequences ({int(sequences['length'].sum()):,} bp) read from each "
                f"SpliceAI track in `{args.spliceai_dir}`: (1) with TOGA2's command and parsing, (2) with plain "
                f"bigWigToWig. Sites counted at probability >= {args.min_prob} (report only; TOGA2 uses its default "
                "--min_splice_prob 0.02)."
            ),
            "\n## Numbers\n",
            "| " + " | ".join(table.columns) + " |",
            "|" + "---|" * len(table.columns),
            *["| " + " | ".join(str(value) for value in row) + " |" for row in table.itertuples(index=False)],
            "\n## Output files\n",
            f"- `{args.out_table}`",
        ]
        status = "OK" if readable else "OK (TOGA2 cannot read SpliceAI)"
    except Exception:
        log.error(traceback.format_exc())
        report.insert(0, f"**Failed.** See the full log: `{log_path}`.\n")
    finally:
        write_step_report(report_path, "06_check_spliceai_tracks", args.dataset, status, report)
    if status == "FAILED" or (args.stop_if_unreadable and not readable):
        sys.exit(1)


if __name__ == "__main__":
    main()
