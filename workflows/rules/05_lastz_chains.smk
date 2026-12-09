# Step 05: genome alignment chains with make_lastz_chains v2.0.9, each reference (target) vs the query.
# make_lastz_chains runs its LASTZ/chaining jobs through Nextflow: locally ('local'; on the Mac at most 3 jobs at once,
# because each job asks for 16 GB) or as SLURM jobs ('slurm'), set in config/params.yaml (chains.executor).
# Inputs are the step 04 2bit files (version 0, names without dots), which v2.0.9 requires.


def chain_label(genome_id):
    """Short name without dots for make_lastz_chains file names."""
    return genome_id.replace(".", "_")


rule step05:
    input:
        [f"{OUT}/05_{g}_vs_{QUERY}.chain.gz" for g in REFERENCES],


rule make_lastz_chains:
    input:
        target=f"{OUT}/04_{{reference}}.2bit",
        query=f"{OUT}/04_{QUERY}.2bit",
    output:
        f"{OUT}/05_{{reference}}_vs_{QUERY}.chain.gz",
    wildcard_constraints:
        reference="|".join(REFERENCES),
    params:
        folder=lambda wildcards: os.path.abspath(f"{OUT}/05_{wildcards.reference}_chains"),
        target_label=lambda wildcards: chain_label(wildcards.reference),
        query_label=chain_label(QUERY),
        target=lambda wildcards, input: os.path.abspath(input.target),
        query=lambda wildcards, input: os.path.abspath(input.query),
        executor=config["chains"]["executor"],
        queue=f"--cluster_queue {config['chains']['cluster_queue']}" if config["chains"]["cluster_queue"] else "",
        chaining_memory=config["chains"]["chaining_memory_gb"],
        guard=heavy_guard("make_lastz_chains"),
    log:
        f"{LOGS}/05_{{reference}}_make_lastz_chains.log",
    threads: 2
    resources:
        # mock: small genomes, so a small reservation lets both references run at once on the Mac
        mem_mb=8000 if DATASET == "mock" else (config["chains"]["chaining_memory_gb"] + 4) * 1000,
        runtime=12 * 60 if DATASET == "mock" else 10 * 24 * 60,
    shell:
        # NXF_SYNTAX_PARSER=v1: v2.0.9's Nextflow scripts use the syntax that Nextflow >= 25.10 rejects by default
        "{params.guard}({LASTZ_CHAINS_ENV} cd {TOOLS[MAKE_LASTZ_CHAINS_DIR]} && NXF_SYNTAX_PARSER=v1"
        " python make_chains.py {params.target_label} {params.query_label} {params.target} {params.query}"
        " --pd {params.folder} -f --executor {params.executor} {params.queue}"
        " --chaining_memory {params.chaining_memory}) > {log} 2>&1"
        " && cp {params.folder}/{params.target_label}.{params.query_label}.final.chain.gz {output}"
