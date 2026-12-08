# Step 01: assembly statistics and masking check of the query and both references (minutes, one job)

STEP01_GENOMES = [QUERY] + REFERENCES


rule step01:
    input:
        f"{TABLES}/01_assembly_stats.tsv",


rule assembly_stats:
    input:
        [genome_fasta(genome_id) for genome_id in STEP01_GENOMES],
    output:
        summary=f"{TABLES}/01_assembly_stats.tsv",
        per_sequence=[f"{OUT}/01_{genome_id}_masking_per_sequence.tsv" for genome_id in STEP01_GENOMES],
    params:
        genomes=" ".join(f"--genome {g}={genome_fasta(g)}" for g in STEP01_GENOMES),
    resources:
        mem_mb=4000,
        runtime=60,
    shell:
        "python scripts/01_assembly_stats.py --dataset {DATASET} {params.genomes} "
        "--summary {output.summary} --per-sequence-dir {OUT}"
