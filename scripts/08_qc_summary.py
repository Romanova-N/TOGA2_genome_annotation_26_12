"""Step 08: one QC table for all annotations (S1, S2, S3, the RefSeq comparisons) plus the query assembly (BUSCO
genome mode).

Called by the workflow (rule qc_summary):
    python scripts/08_qc_summary.py --dataset mock --annotations S1 S2 S3 ID ... --work-folder data/interim/mock
        --busco-lineage sauropsida_odb10 --query crhom_ASM3850303v1
        --toga2 S1=<S1 folder> --toga2 S2=<S2 folder> --toga2 S3=<S3 folder>
        --out results/tables/mock/08_annotation_qc.tsv
One row per annotation: gene structure statistics, BUSCO protein mode, OMArk, TOGA2 gene classes (TOGA2 settings
only). TOGA2 classes are counted per query gene (best projection) in the same way for every setting, because
toga2.py integrate (S3) writes no loss_summary.tsv.
The last row is the query assembly in BUSCO genome mode.
"""

import argparse
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

from src.common import md5_of, start_step_log, write_step_report
from src.nb08_annotation_qc import read_busco_summary, read_omark_summary, toga2_gene_classes


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dataset", required=True, choices=["mock", "full"])
    parser.add_argument("--annotations", required=True, nargs="+")
    parser.add_argument("--work-folder", required=True, type=Path)
    parser.add_argument("--busco-lineage", required=True)
    parser.add_argument("--query", required=True)
    parser.add_argument(
        "--toga2", required=True, action="append", help="SETTING=FOLDER: TOGA2 output folder of a setting (repeat)"
    )
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()

    log, log_path, report_path = start_step_log("08_qc_summary", args.dataset)
    report = []
    status = "FAILED"
    try:
        folder = args.work_folder
        toga2_folders = {}
        for item in args.toga2:
            setting, path = item.split("=", 1)
            toga2_folders[setting] = Path(path)
        rows = []
        for annotation in args.annotations:
            structure = folder / f"08_{annotation}_structure.tsv"
            busco = folder / "08_busco" / annotation / f"short_summary.specific.{args.busco_lineage}.{annotation}.json"
            omark = folder / "08_omark" / annotation / f"{annotation}.sum"
            for path in [structure, busco, omark]:
                log.info("input %s md5 %s", path, md5_of(path))
            row = pd.read_csv(structure, sep="\t").iloc[0].to_dict()
            row |= read_busco_summary(busco) | read_omark_summary(omark)
            toga2_folder = toga2_folders.get(annotation)
            if toga2_folder:
                genes, bed = toga2_folder / "query_genes.tsv", toga2_folder / "query_annotation.bed"
                for path in [genes, bed]:
                    log.info("input %s md5 %s", path, md5_of(path))
                row |= toga2_gene_classes(genes, bed)
            rows.append(row)
        genome_name = f"{args.query}_genome"
        busco_name = f"short_summary.specific.{args.busco_lineage}.{genome_name}.json"
        busco_genome = folder / "08_busco" / genome_name / busco_name
        log.info("input %s md5 %s", busco_genome, md5_of(busco_genome))
        rows.append({"annotation": f"{args.query} assembly (BUSCO genome mode)"} | read_busco_summary(busco_genome))
        table = pd.DataFrame(rows)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        table.to_csv(args.out, sep="\t", index=False)
        log.info("output %s md5 %s", args.out, md5_of(args.out))
        shown = ["annotation", "genes", "busco_C", "busco_F", "busco_M", "omark_single", "omark_consistent"]
        shown = [column for column in shown if column in table.columns]
        report += [
            "## What was done\n",
            f"- {len(args.annotations)} annotations + the query assembly; columns: {', '.join(table.columns)}.",
            "\n## Main values\n",
            table[shown].to_markdown(index=False),
            "\n## Output files\n",
            f"- `{args.out}`",
        ]
        status = "OK"
    except Exception:
        log.error(traceback.format_exc())
        report.insert(0, f"**Failed.** See the full log: `{log_path}`.\n")
    finally:
        write_step_report(report_path, "08_qc_summary", args.dataset, status, report)
    if status != "OK":
        sys.exit(1)


if __name__ == "__main__":
    main()
