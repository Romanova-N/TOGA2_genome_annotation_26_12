"""Step 08: one protein per gene (longest) for one annotation, and its gene structure statistics.

Called by the workflow (rule prepare_proteome):
    TOGA2 annotation:  python scripts/08_prepare_proteome.py --dataset mock --annotation-id S1 --kind toga2
                           --proteins protein.fa.gz --genes query_genes.tsv --bed query_annotation.bed
                           --toga2-classes FI,I,PI,UL --out-faa S1_proteins.faa --out-stats S1_structure.tsv
    RefSeq annotation: python scripts/08_prepare_proteome.py --dataset mock --annotation-id ID --kind refseq
                           --proteins protein.faa(.gz) --gff genomic.gff(.gz) --out-faa ... --out-stats ...
The same rule (longest protein per gene, ties by protein ID) is used for every annotation, so BUSCO and OMArk
compare like with like. TOGA2 annotations: only projections of the given loss classes (--toga2-classes), because
lost / missing projections can carry stop codons or gaps and RefSeq protein files have no such genes.
"""

import argparse
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

from src.common import md5_of, start_step_log, write_step_report
from src.nb08_annotation_qc import (
    cds_structure_from_bed12,
    cds_structure_from_gff,
    keep_toga2_classes,
    longest_per_gene,
    refseq_proteins,
    structure_summary,
    toga2_proteins,
    write_proteome,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dataset", required=True, choices=["mock", "full"])
    parser.add_argument("--annotation-id", required=True)
    parser.add_argument("--kind", required=True, choices=["toga2", "refseq"])
    parser.add_argument("--proteins", required=True, type=Path)
    parser.add_argument("--genes", type=Path, help="TOGA2 query_genes.tsv")
    parser.add_argument("--bed", type=Path, help="TOGA2 query_annotation.bed")
    parser.add_argument("--toga2-classes", help="TOGA2 loss classes to keep, comma-separated (e.g. FI,I,PI,UL)")
    parser.add_argument("--gff", type=Path, help="RefSeq GFF3")
    parser.add_argument("--out-faa", required=True, type=Path)
    parser.add_argument("--out-stats", required=True, type=Path)
    args = parser.parse_args()

    log, log_path, report_path = start_step_log(f"08_prepare_proteome_{args.annotation_id}", args.dataset)
    report = []
    status = "FAILED"
    try:
        inputs = [args.proteins] + [p for p in [args.genes, args.bed, args.gff] if p]
        for path in inputs:
            log.info("input %s md5 %s", path, md5_of(path))
        class_note = ""
        if args.kind == "toga2":
            proteins = toga2_proteins(args.proteins, args.genes)
            classes = args.toga2_classes.split(",")
            kept = keep_toga2_classes(proteins, args.bed, classes)
            class_note = (
                f" Only projections of classes {', '.join(classes)} kept: {len(kept)} of {len(proteins)} proteins, "
                f"{kept['gene'].nunique()} of {proteins['gene'].nunique()} genes."
            )
            log.info("classes %s:%s", classes, class_note)
            proteins = kept
        else:
            proteins = refseq_proteins(args.proteins, args.gff)
        log.info("%d proteins of %d genes", len(proteins), proteins["gene"].nunique())
        chosen = longest_per_gene(proteins)
        if args.kind == "toga2":
            structure = cds_structure_from_bed12(args.bed, set(chosen["protein_id"]))
        else:
            structure = cds_structure_from_gff(args.gff, set(chosen["protein_id"]))
        summary = {"annotation": args.annotation_id, "proteins_in_input": len(proteins)}
        summary |= structure_summary(chosen, structure)
        write_proteome(chosen, args.out_faa)
        pd.DataFrame([summary]).to_csv(args.out_stats, sep="\t", index=False)
        for path in [args.out_faa, args.out_stats]:
            log.info("output %s md5 %s", path, md5_of(path))
        report += [
            "## What was done\n",
            (
                f"- {args.annotation_id} ({args.kind}): {len(proteins)} proteins of {summary['genes']} genes in; "
                f"longest protein per gene kept -> {summary['genes']} proteins.{class_note}"
            ),
            (
                f"- Median protein length {summary['median_protein_length']}, median coding exons "
                f"{summary['median_coding_exons']}, single-coding-exon fraction "
                f"{summary['single_coding_exon_fraction']:.3f}."
            ),
            (
                f"- Proteins with an internal stop ('*'): {summary['proteins_with_internal_stop']}; proteins without "
                f"structure in the annotation file: {summary['proteins_without_structure']}."
            ),
            "\n## Output files\n",
            f"- `{args.out_faa}`",
            f"- `{args.out_stats}`",
        ]
        status = "OK"
    except Exception:
        log.error(traceback.format_exc())
        report.insert(0, f"**Failed.** See the full log: `{log_path}`.\n")
    finally:
        write_step_report(report_path, f"08_prepare_proteome {args.annotation_id}", args.dataset, status, report)
    if status != "OK":
        sys.exit(1)


if __name__ == "__main__":
    main()
