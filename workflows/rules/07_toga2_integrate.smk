# Step 07: setting S3 = the TOGA2 runs with C. siamensis (S1) and A. mississippiensis (S2) combined by
# toga2.py integrate.
# The run order in the input JSON sets the priority in ties (C. siamensis first: owner 2026-12-11, see params.yaml).
# The query sequence sizes are needed for the UCSC browser (BigBed) file of the combined annotation.
# Input BED = each run's query_annotation.with_utrs.bed (UTRs projected from the reference), so S3 keeps UTRs like S1 and S2;
# integrate picks projections by CDS coordinates and coding exons and copies the BED lines unchanged (TOGA2 2.0.12).
# Tools: twoBitToFa and TOGA2 from the toga2 container.


rule step07:
    input:
        f"{setting_folder('S3')}/query_annotation.bed",


rule query_sequence_sizes:
    input:
        f"{OUT}/04_{QUERY}.2bit",
    output:
        f"{OUT}/07_{QUERY}_sequence_sizes.tsv",
    shell:
        "{TOGA2} twoBitToFa {input} stdout"
        " | awk '/^>/ {{if (name) print name \"\\t\" size; name = substr($1, 2); size = 0; next}}"
        " {{size += length($0)}} END {{print name \"\\t\" size}}' > {output}"


rule toga2_integrate_input:
    input:
        runs=expand(rules.toga2_run.output, reference=REFERENCES),
        isoforms=[f"{OUT}/04_{g}_toga2_input/toga.isoforms.tsv" for g in REFERENCES],
    output:
        f"{OUT}/07_S3_integrate_input.json",
    run:
        import json

        runs = {}
        for priority, reference in enumerate(REFERENCES, start=1):
            folder = Path(OUT) / f"06_{reference}_toga2"
            runs[reference] = {
                "query_bed": str((folder / "query_annotation.with_utrs.bed").resolve()),
                "exon_meta": str((folder / "meta" / "exon_meta.tsv.gz").resolve()),
                "protein_file": str((folder / "protein.fa.gz").resolve()),
                "nucleotide_file": str((folder / "nucleotide.fa.gz").resolve()),
                "reference_isoforms": str(Path(f"{OUT}/04_{reference}_toga2_input/toga.isoforms.tsv").resolve()),
                "priority": priority,
            }
            # UCSC browser files: the annotation track and its decorator (inactivating mutations; without it
            # integrate writes an empty decorator track)
            bigbed = list((folder / "ucsc_browser_files").glob("*.bb"))
            decorator = [path for path in bigbed if path.name.endswith(".decorator.bb")]
            bigbed = [path for path in bigbed if not path.name.endswith(".decorator.bb")]
            if bigbed:
                runs[reference]["ucsc_bigbed"] = str(bigbed[0].resolve())
            if decorator:
                runs[reference]["decorator_bigbed"] = str(decorator[0].resolve())
        Path(output[0]).write_text(json.dumps(runs, indent=2) + "\n")


rule toga2_integrate:
    input:
        json=rules.toga2_integrate_input.output,
        sizes=rules.query_sequence_sizes.output,
    output:
        bed=f"{setting_folder('S3')}/query_annotation.bed",
        genes=f"{setting_folder('S3')}/query_genes.tsv",
        by_reference=f"{setting_folder('S3')}/query_genes_by_reference.tsv",
        protein=f"{setting_folder('S3')}/protein.fa.gz",
        summary=f"{setting_folder('S3')}/summary.txt",
    params:
        folder=setting_folder("S3"),
        statuses=config["integrate"]["accepted_statuses"],
    log:
        f"{LOGS}/07_S3_toga2_integrate.log",
    threads: 1
    resources:
        mem_mb=8000,
        runtime=60 if DATASET == "mock" else 24 * 60,
    shell:
        "({TOGA2} {TOGA2_PY} integrate --ref_data {input.json} -o {params.folder}"
        " --query_name {QUERY} -l {params.statuses} --chrom_sizes {input.sizes} -v) > {log} 2>&1"
