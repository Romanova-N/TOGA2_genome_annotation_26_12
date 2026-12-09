# Step 03: repeat masking. RepeatModeler 2 builds a de novo repeat library of the genome, RepeatMasker soft-masks
# the genome with it (-xsmall: repeats lowercase, everything else uppercase; earlier masking is replaced).
# Which genomes: repeat_masking.genomes_mock / genomes_full in config/params.yaml.
# Full data: RepeatModeler runs for days (docs/resources.md). If it is interrupted, Snakemake starts it again from
# the beginning; RepeatModeler itself can resume with -recoverDir (see its help), which is not automated here.


def step03_genomes():
    key = "genomes_mock" if DATASET == "mock" else "genomes_full"
    genomes = config["repeat_masking"][key]
    if not isinstance(genomes, list):
        raise ValueError(f"repeat_masking.{key} in config/params.yaml is not decided yet ({genomes})")
    return genomes


def repeat_input(wildcards):
    """RepeatModeler and RepeatMasker need a plain FASTA: .gz references are unpacked first."""
    source = genome_fasta(wildcards.genome)
    if source.endswith(".gz"):
        return f"{OUT}/03_{wildcards.genome}_input.fa"
    return source


def summary_genome_arguments(wildcards):
    """--genome ID=original FASTA --genome ... for the summary script (it reads .gz itself)."""
    return " ".join(f"--genome {g}={genome_fasta(g)}" for g in step03_genomes())


rule step03:
    input:
        lambda wildcards: f"{TABLES}/03_repeat_masking_summary.tsv" if step03_genomes() else [],


rule unpack_genome_for_repeats:
    input:
        lambda wildcards: genome_fasta(wildcards.genome),
    output:
        temp(f"{OUT}/03_{{genome}}_input.fa"),
    shell:
        "gzip -dc {input} > {output}"


rule repeatmodeler_database:
    input:
        repeat_input,
    output:
        f"{OUT}/03_{{genome}}_repeatmodeler/{{genome}}.translation",
    log:
        f"{LOGS}/03_{{genome}}_builddatabase.log",
    conda:
        "../envs/repeats.yml"
    shell:
        "BuildDatabase -name {OUT}/03_{wildcards.genome}_repeatmodeler/{wildcards.genome} {input} > {log} 2>&1"


rule repeatmodeler:
    input:
        rules.repeatmodeler_database.output,
    output:
        f"{OUT}/03_{{genome}}_repeatmodeler/{{genome}}-families.fa",
    log:
        f"{LOGS}/03_{{genome}}_repeatmodeler.log",
    params:
        folder=f"{OUT}/03_{{genome}}_repeatmodeler",
        ltr="-LTRStruct" if config["repeat_masking"]["ltr_structural_search"] else "",
        seed=config["seed"],
        guard=heavy_guard("repeatmodeler"),
    threads: 32
    resources:
        mem_mb=8000 if DATASET == "mock" else 96000,
        runtime=12 * 60 if DATASET == "mock" else 7 * 24 * 60,
    conda:
        "../envs/repeats.yml"
    shell:
        # RepeatModeler writes its working folders into the current folder, hence the cd
        "{params.guard}(cd {params.folder} && RepeatModeler -database {wildcards.genome} -threads {threads} {params.ltr}"
        " -srand {params.seed}) > {log} 2>&1"


rule repeatmasker:
    input:
        genome=repeat_input,
        library=rules.repeatmodeler.output,
    output:
        masked=f"{OUT}/03_{{genome}}_softmasked.fa",
        table=f"{OUT}/03_{{genome}}_repeatmasker.tbl",
        annotation=f"{OUT}/03_{{genome}}_repeatmasker.out",
    log:
        f"{LOGS}/03_{{genome}}_repeatmasker.log",
    params:
        folder=f"{OUT}/03_{{genome}}_repeatmasker",
        # -pa = number of parallel search jobs; each RMBlast job uses 4 threads (RepeatMasker help)
        parallel_jobs=lambda wildcards, threads: max(1, threads // 4),
        guard=heavy_guard("repeatmasker"),
    threads: 32
    resources:
        mem_mb=8000 if DATASET == "mock" else 32000,
        runtime=4 * 60 if DATASET == "mock" else 2 * 24 * 60,
    conda:
        "../envs/repeats.yml"
    shell:
        """
        {params.guard}
        RepeatMasker -lib {input.library} -xsmall -pa {params.parallel_jobs} -dir {params.folder} {input.genome} \
            > {log} 2>&1
        name=$(basename {input.genome})
        mv {params.folder}/$name.masked {output.masked}
        cp {params.folder}/$name.tbl {output.table}
        cp {params.folder}/$name.out {output.annotation}
        """


rule repeat_masking_summary:
    input:
        genomes=lambda wildcards: [genome_fasta(g) for g in step03_genomes()],
        libraries=lambda wildcards: [f"{OUT}/03_{g}_repeatmodeler/{g}-families.fa" for g in step03_genomes()],
        masked=lambda wildcards: [f"{OUT}/03_{g}_softmasked.fa" for g in step03_genomes()],
    output:
        f"{TABLES}/03_repeat_masking_summary.tsv",
    params:
        genomes=summary_genome_arguments,
    resources:
        mem_mb=4000,
        runtime=60,
    shell:
        "python scripts/03_repeat_masking_summary.py --dataset {DATASET} {params.genomes}"
        " --interim-dir {OUT} --summary {output}"
