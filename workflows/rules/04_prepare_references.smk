# Step 04: genomes as 2bit files with tool-safe names ('.' -> '_', see src/nb04_prepare_references.py) and TOGA2
# reference input from each reference GFF (toga2.py prepare-input: transcript filtering, gene-isoform table,
# U12 intron classification with intronIC, reference-specific CESAR2 profiles). All RefSeq isoforms are given;
# prepare-input's own filters (e.g. isoforms < relative_length_threshold of the longest) apply.
# Tools: faToTwoBit and TOGA2 from the toga2 container.


rule step04:
    input:
        [f"{OUT}/04_{g}.2bit" for g in [QUERY] + REFERENCES],
        [f"{OUT}/04_{g}_toga2_input/toga.transcripts.bed" for g in REFERENCES],


rule prepare_query_genome:
    input:
        lambda wildcards: masked_fasta(QUERY),
    output:
        twobit=f"{OUT}/04_{QUERY}.2bit",
        names=f"{OUT}/04_{QUERY}_sequence_names.tsv",
    resources:
        mem_mb=8000,
        runtime=120,
    shell:
        "python scripts/04_prepare_genome.py --dataset {DATASET} --genome-id {QUERY} --fasta {input}"
        " --out-2bit {output.twobit} --out-names {output.names} --fatotwobit \"{TOGA2} faToTwoBit\""


rule prepare_reference_genome:
    input:
        fasta=lambda wildcards: masked_fasta(wildcards.reference),
        gff=lambda wildcards: reference_gff(wildcards.reference),
    output:
        twobit=f"{OUT}/04_{{reference}}.2bit",
        names=f"{OUT}/04_{{reference}}_sequence_names.tsv",
        gff=f"{OUT}/04_{{reference}}_annotation.gff",
    wildcard_constraints:
        reference="|".join(REFERENCES),
    resources:
        mem_mb=8000,
        runtime=120,
    shell:
        "python scripts/04_prepare_genome.py --dataset {DATASET} --genome-id {wildcards.reference}"
        " --fasta {input.fasta} --gff {input.gff}"
        " --out-2bit {output.twobit} --out-names {output.names} --out-gff {output.gff}"
        " --fatotwobit \"{TOGA2} faToTwoBit\""


rule toga2_prepare_input:
    input:
        twobit=f"{OUT}/04_{{reference}}.2bit",
        gff=f"{OUT}/04_{{reference}}_annotation.gff",
    output:
        transcripts=f"{OUT}/04_{{reference}}_toga2_input/toga.transcripts.bed",
        isoforms=f"{OUT}/04_{{reference}}_toga2_input/toga.isoforms.tsv",
        u12=f"{OUT}/04_{{reference}}_toga2_input/toga.U12introns.bed",
        rejected=f"{OUT}/04_{{reference}}_toga2_input/rejected_items.tsv",
        profiles=directory(f"{OUT}/04_{{reference}}_toga2_input/CESAR2.0_profiles"),
    wildcard_constraints:
        reference="|".join(REFERENCES),
    params:
        folder=f"{OUT}/04_{{reference}}_toga2_input",
        length_threshold=config["prepare_input"]["relative_length_threshold"],
    log:
        f"{LOGS}/04_{{reference}}_toga2_prepare_input.log",
    threads: 8
    resources:
        # full data: 8 GB was killed (out of memory) in intronIC, 8 workers on a whole reference genome (2026-12-12)
        mem_mb=8000 if DATASET == "mock" else 64000,
        runtime=240,
    shell:
        # prepare-input writes rejected_items.tsv only if it rejected something (TOGA2 2.0.12, input_producer.py):
        # an empty file then means "nothing rejected"
        "{TOGA2} {TOGA2_PY} prepare-input --ref_2bit {input.twobit} --ref_annot {input.gff} -f gff"
        " -o {params.folder} --intronic_cores {threads} --relative_length_threshold {params.length_threshold}"
        " > {log} 2>&1 && touch {output.rejected}"
