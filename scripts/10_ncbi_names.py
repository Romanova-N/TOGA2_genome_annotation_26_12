"""Step 10: copies of a TOGA2 setting's annotation files with the query's NCBI sequence names.

Called by the workflow (rule ncbi_names), once per setting (S1 = TOGA2 with C. siamensis, S2 = with the alligator,
S3 = both integrated):
    python scripts/10_ncbi_names.py --dataset mock --setting S1 --names 04_<query>_sequence_names.tsv
        --sizes 07_<query>_sequence_sizes.tsv --toga2-folder data/interim/mock/06_<reference>_toga2
        --out-folder data/processed/mock/10_S1_ncbi_names
Runs inside the TOGA2 image (UCSC bigBedToBed / bedToBigBed and TOGA2's BigBed schemas).
Files translated (if TOGA2 wrote them; query_annotation.bed is required): see FILES below, the UCSC browser files
(annotation and decorator BigBed; their search index .ix/.ixx holds no sequence names and is copied) and the
sequence sizes the browser needs. Files without sequence names (protein/nucleotide FASTA, gene and orthology tables)
are not copied: use them from the TOGA2 folder.
Check: each translated file, translated back with the reversed table, must be identical to TOGA2's file.
"""

import argparse
import shutil
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.common import md5_of, start_step_log, write_step_report
from src.nb10_ncbi_names import open_text, read_name_table, rebuild_bigbed, translate_file

# TOGA2 output files (relative to its output folder) that contain query sequence names, and their format
FILES = {
    "query_annotation.bed": "bed",
    "query_annotation.with_utrs.bed": "bed",
    "query_genes.bed": "bed",
    "query_annotation.gtf.gz": "gtf",
    "processed_pseudogenes.bed": "bed",
    "inactivating_mutations.tsv": "tsv_chrom",
}
REQUIRED = "query_annotation.bed"
BROWSER_FOLDER = "ucsc_browser_files"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dataset", required=True, choices=["mock", "full"])
    parser.add_argument("--setting", required=True)
    parser.add_argument("--names", required=True, type=Path, help="step 04 name table of the query")
    parser.add_argument("--sizes", required=True, type=Path, help="query sequence sizes, tool-safe names (step 07)")
    parser.add_argument("--toga2-folder", required=True, type=Path)
    parser.add_argument("--out-folder", required=True, type=Path)
    args = parser.parse_args()

    log, log_path, report_path = start_step_log(f"10_ncbi_names_{args.setting}", args.dataset)
    report = []
    status = "FAILED"
    try:
        names = read_name_table(args.names)
        n_renamed = sum(safe != original for safe, original in names.items())
        log.info(
            "name table %s md5 %s: %d sequences, %d renamed in step 04",
            args.names,
            md5_of(args.names),
            len(names),
            n_renamed,
        )
        if not (args.toga2_folder / REQUIRED).exists():
            raise FileNotFoundError(f"{args.toga2_folder / REQUIRED} is missing")
        args.out_folder.mkdir(parents=True, exist_ok=True)
        rows = []
        missing = []
        for file_name, kind in FILES.items():
            path_in = args.toga2_folder / file_name
            if not path_in.exists():
                missing.append(file_name)
                continue
            path_out = args.out_folder / f"10_{args.setting}_{file_name}"
            counts = translate_file(path_in, path_out, kind, names)
            # check: renaming the new names back must give exactly the names in TOGA2's file
            check_path = args.out_folder / ".round_trip_check.tmp"
            translate_file(path_out, check_path, kind, {original: safe for safe, original in names.items()})
            with open_text(path_in, "r") as original, open(check_path) as round_trip:
                identical = original.read() == round_trip.read()
            check_path.unlink()
            if not identical:
                raise RuntimeError(f"{path_out}: translating back does not give TOGA2's file")
            log.info("%s -> %s: %s; md5 %s", path_in, path_out, counts, md5_of(path_out))
            rows.append(f"| `{file_name}` | {counts['lines']} | {counts['lines_translated']} | {counts['sequences']} |")
        report += [
            "## What was done\n",
            (
                f"- Setting {args.setting}: TOGA2 files from `{args.toga2_folder}` copied with the query's NCBI sequence "
                f"names (step 04 table: {len(names)} sequences, {n_renamed} of them renamed '.' -> '_')."
            ),
            (
                "- Check: each translated file, translated back with the reversed table, is identical to TOGA2's file; "
                "a name missing from the table stops the step."
            ),
            "\n## Files\n",
            "| TOGA2 file | lines | lines with a changed name | sequences |",
            "|---|---|---|---|",
            *rows,
        ]
        if missing:
            report.append(f"\nNot written by TOGA2 for this setting (skipped): {', '.join(missing)}")

        # UCSC browser files: sequence sizes with NCBI names, then the annotation and decorator BigBed files
        sizes_out = args.out_folder / f"10_{args.setting}_chrom.sizes"
        size_counts = translate_file(args.sizes, sizes_out, "bed", names)
        log.info("%s -> %s: %s; md5 %s", args.sizes, sizes_out, size_counts, md5_of(sizes_out))
        browser_rows = [f"| `{sizes_out.name}` | {size_counts['lines']} sequences | – |"]
        browser_in = args.toga2_folder / BROWSER_FOLDER
        bigbeds = sorted(browser_in.glob("*.bb"))
        if not bigbeds:
            raise FileNotFoundError(f"no UCSC BigBed files in {browser_in}")
        for bb_in in bigbeds:
            kind = "decorator" if bb_in.name.endswith(".decorator.bb") else "annotation"
            bb_out = args.out_folder / f"10_{args.setting}_{bb_in.name}"
            counts = rebuild_bigbed(bb_in, bb_out, kind, names, sizes_out)
            log.info("%s -> %s (%s): %s; md5 %s", bb_in, bb_out, kind, counts, md5_of(bb_out))
            browser_rows.append(
                f"| `{bb_out.name}` ({kind}) | {counts['records']} records | {counts['names_in_other_columns']} |"
            )
            for index_file in sorted(browser_in.glob(bb_in.stem + ".ix*")):
                index_out = args.out_folder / f"10_{args.setting}_{index_file.name}"
                shutil.copyfile(index_file, index_out)
                browser_rows.append(f"| `{index_out.name}` (search index, copied) | – | – |")
        if not any(path.name.endswith(".decorator.bb") for path in bigbeds):
            report.append("\n**Caveat**: TOGA2 wrote no decorator track (inactivating mutations) for this setting.")
        report += [
            "\n## UCSC browser files\n",
            (
                "Rebuilt with TOGA2's own bedToBigBed options and schemas; sequence names also replaced inside other "
                "columns (query region, HTML exon alignment, decorated item). Same round-trip check as above.\n"
            ),
            "| file | size | names replaced outside column 1 |",
            "|---|---|---|",
            *browser_rows,
        ]
        report.append(
            "\n**Caveats**: protein/nucleotide FASTA and gene tables contain no sequence names and are not copied."
        )
        report += ["\n## Output folder\n", f"- `{args.out_folder}`"]
        status = "OK"
    except Exception:
        log.error(traceback.format_exc())
        report.insert(0, f"**Failed.** See the full log: `{log_path}`.\n")
    finally:
        write_step_report(report_path, f"10_ncbi_names {args.setting}", args.dataset, status, report)
    if status != "OK":
        sys.exit(1)


if __name__ == "__main__":
    main()
