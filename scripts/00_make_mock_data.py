"""Step 00: make the small matched test dataset (mock data) for running the whole workflow quickly.

1. C. siamensis region: the 10 Mb window whose protein-coding gene count is closest to the median of all windows;
   its sequence and the genes lying entirely inside it.
2. Query scaffolds: the region is aligned to the whole C. rhombifer assembly (minimap2); scaffolds are kept by
   aligned fraction and mapping quality (cut-offs from config/params.yaml).
3. A. mississippiensis region: the stretch holding most of the gene symbols of the C. siamensis region.
4. Comparison annotations: proteins and GFF lines of a seeded random sample of protein-coding genes each.

Run from the project folder, in the croc_toga2 environment:
    python scripts/00_make_mock_data.py [--threads N] [--overwrite]
Outputs: data/interim/00_mock/ (file list: 00_mock_files.tsv); logs/00_make_mock_data_<time>.log and _report.md
"""

import argparse
import logging
import shutil
import sys
import traceback
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd  # noqa: E402

from src.common import (  # noqa: E402
    genomes_with_role,
    md5_of,
    raw_file,
    read_genome_sheet,
    read_gff,
    read_params,
    read_sequence_lengths,
    run_command,
    seeded_sample,
    write_gff,
)
from src.nb00_mock_data import (  # noqa: E402
    choose_median_window,
    count_genes_in_windows,
    find_matching_region,
    covered_bases,
    read_paf,
    region_name,
    scaffold_coverage,
    subset_gff_to_region,
)
from src.paths import DATA_INTERIM, LOGS_DIR, PROJECT_DIR, read_refs  # noqa: E402

OUT_DIR = DATA_INTERIM / "00_mock"


def relative(path: Path) -> str:
    """Path relative to the project folder, for logs and reports."""
    try:
        return str(path.relative_to(PROJECT_DIR))
    except ValueError:
        return str(path)


def count_fasta_records(path: Path) -> int:
    with open(path) as handle:
        return sum(1 for line in handle if line.startswith(">"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--threads", type=int, help="threads for minimap2 (default: resources.local.threads)")
    parser.add_argument("--overwrite", action="store_true", help="replace an existing data/interim/00_mock/")
    args = parser.parse_args()

    stamp = datetime.now().strftime("%Y-%m-%d_%H%M")
    LOGS_DIR.mkdir(exist_ok=True)
    log_path = LOGS_DIR / f"00_make_mock_data_{stamp}.log"
    report_path = LOGS_DIR / f"00_make_mock_data_{stamp}_report.md"
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(message)s",
        handlers=[logging.FileHandler(log_path), logging.StreamHandler(sys.stdout)],
    )
    log = logging.getLogger("00_make_mock_data")
    report = []  # report lines, written at the end even if the run fails
    caveats = []
    status = "FAILED"
    try:
        make_mock_data(args, log, report, caveats)
        status = "OK"
    except Exception:
        log.error(traceback.format_exc())
        report.insert(0, f"**Failed.** See the full log: `{relative(log_path)}`.\n")
    finally:
        with open(report_path, "w") as handle:
            handle.write(f"# 00_make_mock_data — {status}\n\n")
            handle.write(f"Run {stamp}; test data only: not for biological interpretation.\n\n")
            handle.write("\n".join(report) + "\n")
            handle.write("\n## Caveats\n\n" + ("\n".join(f"- {c}" for c in caveats) if caveats else "- none") + "\n")
        log.info("report: %s", relative(report_path))
    if status != "OK":
        sys.exit(1)


def make_mock_data(args, log, report, caveats) -> None:
    log.info("command: %s", " ".join(sys.argv))
    params = read_params()
    mock = params["mock"]
    seed = params["seed"]
    threads = args.threads or params["resources"]["local"]["threads"]
    log.info("parameters: mock = %s; seed = %s; threads = %s", mock, seed, threads)
    for tool_version in ["minimap2 --version", "seqkit version", "samtools --version | head -1"]:
        log.info("version: %s", run_command(tool_version, log).strip())

    genome_sheet = read_genome_sheet()
    query_id = genomes_with_role(genome_sheet, "query")[0]
    reference_id = genomes_with_role(genome_sheet, "reference_S1_S2")[0]
    second_reference_id = genomes_with_role(genome_sheet, "reference_S2")[0]
    comparison_ids = genomes_with_role(genome_sheet, "comparison")
    query_fasta = read_refs(["CRHOM_GENOME_FA"])["CRHOM_GENOME_FA"]

    if OUT_DIR.exists() and any(OUT_DIR.iterdir()):
        if not args.overwrite:
            raise SystemExit(f"{relative(OUT_DIR)} already exists; rerun with --overwrite to replace it")
        log.info("--overwrite: removing %s", relative(OUT_DIR))
        shutil.rmtree(OUT_DIR)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest = []  # genome_id, kind, file

    inputs = [query_fasta] + [raw_file(g, "_genomic.fna.gz") for g in [reference_id, second_reference_id]]
    for input_path in inputs:
        log.info("input: %s md5 %s", input_path, md5_of(input_path))

    report.append("## What was done\n")
    report.append("| Step | Result |\n|---|---|")

    # 1. C. siamensis region -----------------------------------------------------------------------------------
    log.info("=== 1. %s region", reference_id)
    reference_gff_path = raw_file(reference_id, "_genomic.gff.gz")
    reference_gff = read_gff(reference_gff_path)
    reference_lengths = read_sequence_lengths(reference_gff_path)
    window_bp = int(mock["reference_region_size_mb"] * 1_000_000)
    windows = count_genes_in_windows(reference_gff, reference_lengths, window_bp)
    chosen = choose_median_window(windows, seed)
    seqid, start, end = chosen["seqid"], int(chosen["start"]), int(chosen["end"])
    windows["chosen"] = (windows["seqid"] == seqid) & (windows["start"] == start)
    windows.to_csv(OUT_DIR / "00_reference_windows.tsv", sep="\t", index=False)
    median_genes = windows["n_protein_coding_genes"].median()
    log.info("%d windows; median %.1f genes; chosen %s:%d-%d", len(windows), median_genes, seqid, start, end)

    region = region_name(seqid, start, end)
    reference_fasta = OUT_DIR / f"00_{reference_id}_genome.fa"
    run_command(
        f"seqkit grep -p {seqid} {raw_file(reference_id, '_genomic.fna.gz')} | seqkit subseq -r {start}:{end}"
        f" | seqkit replace -p '.+' -r {region} > {reference_fasta}",
        log,
    )
    reference_region_gff = subset_gff_to_region(reference_gff, seqid, start, end)
    reference_region_gff_path = OUT_DIR / f"00_{reference_id}_annotation.gff"
    write_gff(reference_region_gff, reference_region_gff_path, {region: window_bp})
    region_genes = reference_region_gff[
        (reference_region_gff["type"] == "gene") & (reference_region_gff["gene_biotype"] == "protein_coding")
    ]
    manifest += [(reference_id, "genome", reference_fasta), (reference_id, "annotation", reference_region_gff_path)]
    report.append(
        f"| 1. {reference_id} region | {len(windows)} windows of {mock['reference_region_size_mb']} Mb; median "
        f"{median_genes:g} protein-coding genes per window; chosen `{seqid}:{start}-{end}` with "
        f"{int(chosen['n_protein_coding_genes'])} genes entirely inside (all windows: `00_reference_windows.tsv`) |"
    )

    # 2. Query scaffolds ---------------------------------------------------------------------------------------
    log.info("=== 2. %s scaffolds aligning to the region", query_id)
    # Region aligned TO the query: mapping quality then means "one clear best place in the whole query"
    paf_path = OUT_DIR / "00_reference_region_vs_query.paf"
    run_command(
        f"minimap2 -x {mock['minimap2_preset']} -t {threads} --secondary=no {query_fasta} {reference_fasta}"
        f" > {paf_path}",
        log,
    )
    paf = read_paf(paf_path)
    coverage = scaffold_coverage(paf, mock["min_mapping_quality"])
    coverage["kept"] = coverage["aligned_fraction"] >= mock["min_query_alignment_coverage"]
    coverage.to_csv(OUT_DIR / "00_query_scaffolds.tsv", sep="\t", index=False)
    kept = coverage[coverage["kept"]]
    if kept.empty:
        raise RuntimeError("no query scaffold passes the alignment cut-offs")
    names_file = OUT_DIR / "00_query_scaffold_names.txt"
    names_file.write_text("\n".join(kept["scaffold"]) + "\n")
    query_mock_fasta = OUT_DIR / f"00_{query_id}_genome.fa"
    run_command(f"samtools faidx {query_fasta} -r {names_file} > {query_mock_fasta}", log)
    manifest.append((query_id, "genome", query_mock_fasta))
    total_query_scaffolds = int(run_command(f"wc -l < {query_fasta}.fai", log).strip())
    good_alignments = paf[paf["mapping_quality"] >= mock["min_mapping_quality"]]
    region_fraction = covered_bases(good_alignments["query_start"], good_alignments["query_end"]) / window_bp
    report.append(
        f"| 2. {query_id} scaffolds | region aligned to all {total_query_scaffolds} query scaffolds with minimap2 "
        f"-x {mock['minimap2_preset']} ({region_fraction:.0%} of the region aligned at mapping quality >= "
        f"{mock['min_mapping_quality']}); {len(coverage)} scaffolds have an alignment; {len(kept)} kept (aligned fraction "
        f">= {mock['min_query_alignment_coverage']} at mapping quality >= {mock['min_mapping_quality']}), "
        f"{kept['length'].sum() / 1e6:.1f} Mb; they cover {kept['aligned_bp_good_mapq'].sum() / 1e6:.1f} Mb "
        f"(per scaffold: `00_query_scaffolds.tsv`) |"
    )

    # 3. A. mississippiensis region ----------------------------------------------------------------------------
    log.info("=== 3. %s region with the same genes", second_reference_id)
    named = region_genes[~region_genes["Name"].str.startswith("LOC")]
    symbols = set(named["Name"])
    second_gff_path = raw_file(second_reference_id, "_genomic.gff.gz")
    second_gff = read_gff(second_gff_path)
    second_lengths = read_sequence_lengths(second_gff_path)
    max_span_bp = int(mock["second_reference_max_span_mb"] * 1_000_000)
    flank_bp = int(mock["second_reference_flank_mb"] * 1_000_000)
    second_seqid, first_start, last_end, in_stretch, all_matches = find_matching_region(
        second_gff, symbols, max_span_bp
    )
    all_matches.assign(in_chosen_stretch=all_matches["ID"].isin(in_stretch["ID"]))[
        ["seqid", "start", "end", "Name", "ID", "in_chosen_stretch"]
    ].to_csv(OUT_DIR / "00_second_reference_matches.tsv", sep="\t", index=False)
    second_start = max(1, first_start - flank_bp)
    second_end = min(second_lengths[second_seqid], last_end + flank_bp)
    second_region = region_name(second_seqid, second_start, second_end)
    second_fasta = OUT_DIR / f"00_{second_reference_id}_genome.fa"
    run_command(
        f"seqkit grep -p {second_seqid} {raw_file(second_reference_id, '_genomic.fna.gz')}"
        f" | seqkit subseq -r {second_start}:{second_end} | seqkit replace -p '.+' -r {second_region}"
        f" > {second_fasta}",
        log,
    )
    second_region_gff = subset_gff_to_region(second_gff, second_seqid, second_start, second_end)
    second_region_gff_path = OUT_DIR / f"00_{second_reference_id}_annotation.gff"
    write_gff(second_region_gff, second_region_gff_path, {second_region: second_end - second_start + 1})
    second_region_genes = second_region_gff[
        (second_region_gff["type"] == "gene") & (second_region_gff["gene_biotype"] == "protein_coding")
    ]
    manifest += [
        (second_reference_id, "genome", second_fasta),
        (second_reference_id, "annotation", second_region_gff_path),
    ]
    n_symbols_found = all_matches["Name"].nunique()
    n_symbols_in_stretch = in_stretch["Name"].nunique()
    report.append(
        f"| 3. {second_reference_id} region | {len(symbols)} gene symbols in the {reference_id} region "
        f"(excluding {len(region_genes) - len(named)} LOC genes); {n_symbols_found} found in {second_reference_id}; "
        f"{n_symbols_in_stretch} in the chosen stretch of `{second_seqid}` (at most "
        f"{mock['second_reference_max_span_mb']} Mb) + {mock['second_reference_flank_mb']} Mb flanks = "
        f"`{second_seqid}:{second_start}-{second_end}` ({(second_end - second_start + 1) / 1e6:.1f} Mb, "
        f"{len(second_region_genes)} protein-coding genes entirely inside; matches: "
        f"`00_second_reference_matches.tsv`) |"
    )
    if n_symbols_in_stretch < 0.5 * len(symbols):
        caveats.append(
            f"Only {n_symbols_in_stretch} of {len(symbols)} gene symbols lie in the chosen {second_reference_id} "
            "stretch: the region is rearranged or split between the two species."
        )
    for genome_id, region_gff in [(reference_id, reference_region_gff), (second_reference_id, second_region_gff)]:
        n_transl_except = int(region_gff["attributes"].str.contains("transl_except=").sum())
        if n_transl_except:
            caveats.append(
                f"{genome_id} region GFF: {n_transl_except} lines have transl_except=(pos:...) attributes, which "
                "keep chromosome coordinates (only the coordinate columns are shifted)."
            )
    if region_fraction < 0.8:
        caveats.append(f"Only {region_fraction:.0%} of the {reference_id} region aligns uniquely to the query assembly.")
    del second_gff

    # 4. Comparison annotations --------------------------------------------------------------------------------
    log.info("=== 4. comparison annotations: random gene samples")
    n_genes = mock["comparison_genes_per_annotation"]
    sample_rows = []
    for genome_id in comparison_ids:
        gff = reference_gff if genome_id == reference_id else read_gff(raw_file(genome_id, "_genomic.gff.gz"))
        protein_coding = gff.loc[(gff["type"] == "gene") & (gff["gene_biotype"] == "protein_coding"), "ID"]
        sampled = seeded_sample(protein_coding.unique().tolist(), n_genes, seed)
        sample_gff = gff[gff["root"].isin(set(sampled))]
        sample_gff_path = OUT_DIR / f"00_{genome_id}_sample_annotation.gff"
        write_gff(sample_gff, sample_gff_path)
        protein_ids = sorted(sample_gff.loc[sample_gff["type"] == "CDS", "protein_id"].dropna().unique())
        ids_file = OUT_DIR / f"00_{genome_id}_sample_protein_ids.txt"
        ids_file.write_text("\n".join(protein_ids) + "\n")
        proteins_path = OUT_DIR / f"00_{genome_id}_sample_proteins.faa"
        run_command(f"seqkit grep -f {ids_file} {raw_file(genome_id, '_protein.faa.gz')} > {proteins_path}", log)
        n_found = count_fasta_records(proteins_path)
        if n_found != len(protein_ids):
            caveats.append(
                f"{genome_id}: {len(protein_ids) - n_found} of {len(protein_ids)} sampled protein IDs "
                "are not in the NCBI protein file."
            )
        sample_rows.append(f"{genome_id}: {len(sampled)} of {protein_coding.nunique()} genes, {n_found} proteins")
        manifest += [(genome_id, "sample_annotation", sample_gff_path), (genome_id, "sample_proteins", proteins_path)]
    report.append(
        f"| 4. comparison samples | {n_genes} random protein-coding genes per annotation (seed {seed}), all their "
        f"isoforms: {'; '.join(sample_rows)} |"
    )

    # File list and checksums ----------------------------------------------------------------------------------
    manifest_table = pd.DataFrame(manifest, columns=["genome_id", "kind", "file"])
    manifest_table["md5"] = [md5_of(path) for path in manifest_table["file"]]
    manifest_table["file"] = [relative(path) for path in manifest_table["file"]]
    manifest_table.to_csv(OUT_DIR / "00_mock_files.tsv", sep="\t", index=False)
    for row in manifest_table.itertuples():
        log.info("output: %s md5 %s", row.file, row.md5)
    report.append("\n## Output files\n")
    report.append(f"In `{relative(OUT_DIR)}/`, listed with md5 in `00_mock_files.tsv`:\n")
    report.append("| Genome | Kind | File |\n|---|---|---|")
    report += [f"| {row.genome_id} | {row.kind} | `{Path(row.file).name}` |" for row in manifest_table.itertuples()]
    log.info("done")


if __name__ == "__main__":
    main()
