# Step 05: genome alignment chains with make_lastz_chains v3.1.7, each reference vs the query.
# make_lastz_chains is a Nextflow pipeline (code in tools/, cloned by scripts/fetch_containers.sh); every step runs in
# the make_lastz_chains container. Alignment parameters: the tool's defaults, written out in config/params.yaml
# (chains.pipeline_parameters), because v3.1.7 keeps them only in its example params file.
# Inputs are the step 04 2bit files (names without dots).
# One job per reference: the whole pipeline runs inside it with Nextflow's local executor, capped at the job's CPUs
# and memory (server: one SLURM job, chains.threads_full / mem_gb_full in chains.partition_full; Mac VM: the local
# budget). The pipeline's own SLURM mode was not used: it queues ~1,000 jobs per reference, more than the server
# allows per user (mock 2026-12-12). A rerun continues with the finished tasks (-resume). Full data: short attempts
# (chains.runtime_h_full) that Snakemake resubmits after a timeout (chains.retries_full), because the server limits
# CPUs x requested time of all running jobs of the project. Memory and time of some tasks are set in
# chains.task_resources (compute only: the pipeline's requests let only 9 LASTZ tasks run at once on a node).
# A reference listed in chains.restart_from_merged_<dataset> starts at gap filling from saved merged chains.

if DATASET == "mock":
    CHAINS_THREADS = config["resources"]["local"]["threads"]
    CHAINS_MEM_GB = config["resources"]["local"]["mem_mb"] // 1000
else:
    CHAINS_THREADS = config["chains"]["threads_full"]
    CHAINS_MEM_GB = config["chains"]["mem_gb_full"]
# memory kept free for the Nextflow head process itself (NXF_OPTS -Xmx4g in the rule below), GB
NEXTFLOW_HEAD_GB = 4

localrules:
    make_lastz_chains_settings,


def chain_label(genome_id):
    """Short name without dots for make_lastz_chains file names."""
    return genome_id.replace(".", "_")


def merged_chains_input(reference):
    """Saved merged chains to start gap filling from (chains.restart_from_merged_<dataset>), or [] for a normal run."""
    if reference not in config["chains"][f"restart_from_merged_{DATASET}"]:
        return []
    return f"{OUT}/05_{reference}_merged_chains/{chain_label(reference)}.{chain_label(QUERY)}.all.chain.gz"


# Chain cleaning (chainc) can be switched off: chains.pipeline_parameters.skip_clean_chain. The pipeline then stops
# after gap filling, without its last step (drop chains below min_chain_score) and without a 07_final file, so this
# rule runs that filter itself on the gap-filled chains, with the pipeline's own command (chaintools filter).
SKIP_CLEAN_CHAIN = config["chains"]["pipeline_parameters"]["skip_clean_chain"]


def finish_chains(reference):
    """Shell command that writes the step 05 output (appended after it): copy the pipeline's final chains or,
    without chain cleaning, filter the gap-filled chains by score."""
    results = os.path.abspath(f"{OUT}/05_{reference}_chains/results")
    names = f"{chain_label(reference)}.{chain_label(QUERY)}"
    if not SKIP_CLEAN_CHAIN:
        return f"cp {results}/07_final/{names}.allfilled.chain.gz"
    min_score = config["chains"]["pipeline_parameters"]["min_chain_score"]
    return (f"{container('make_lastz_chains')} chaintools filter --chain {results}/05_filled_chains/"
            f"{names}.filled.all.chain.gz --threads {CHAINS_THREADS} --min-score {min_score} --gzip --out-chain")


rule step05:
    input:
        [f"{OUT}/05_{g}_vs_{QUERY}.chain.gz" for g in REFERENCES],


rule make_lastz_chains_settings:
    """Pipeline parameters (params.json) and the Nextflow settings for this machine (nextflow.config)."""
    input:
        target=f"{OUT}/04_{{reference}}.2bit",
        query=f"{OUT}/04_{QUERY}.2bit",
        merged=lambda wildcards: merged_chains_input(wildcards.reference),
    output:
        params=f"{OUT}/05_{{reference}}_chains/05_params.json",
        nextflow_config=f"{OUT}/05_{{reference}}_chains/05_nextflow.config",
    wildcard_constraints:
        reference="|".join(REFERENCES),
    params:
        # a param, so that changed pipeline parameters (e.g. skip_clean_chain) rewrite the files and rerun the chains
        pipeline_parameters=config["chains"]["pipeline_parameters"],
    run:
        import json

        folder = Path(output.params).parent.resolve()
        settings = config["chains"]
        pipeline_params = {
            "reference_name": chain_label(wildcards.reference),
            "query_name": chain_label(QUERY),
            "reference_genome": str(Path(input.target).resolve()),
            "query_genome": str(Path(input.query).resolve()),
            "outdir": str(folder / "results"),
            "use_container": True,
        } | settings["pipeline_parameters"]
        # restart at gap filling from saved merged chains: the pipeline's own checkpoint (skips LASTZ and chaining)
        merged = merged_chains_input(wildcards.reference)
        if merged:
            pipeline_params["from"] = "fill_chains"
            pipeline_params["merged_chain_path"] = str(Path(merged).resolve())
        Path(output.params).write_text(json.dumps(pipeline_params, indent=2) + "\n")

        # Requests above these limits are lowered to them (Nextflow resourceLimits), including retries with more
        # memory. Mock: small limits, so several of the tiny jobs run at once within the local budget.
        limits = settings["task_limits_mock"] if DATASET == "mock" else settings["task_limits_full"]
        lines = [
            f"apptainer.runOptions = '--bind {CONTAINER_BINDS}'",
            "process.resourceLimits = ["
            f"cpus: {limits['cpus']}, memory: {limits['memory_gb']}.GB, time: {limits['time_h']}.h]",
            # the pipeline's tasks share the job: at most its CPUs and its memory minus the Nextflow head
            f"executor.cpus = {CHAINS_THREADS}",
            f"executor.memory = '{CHAINS_MEM_GB - NEXTFLOW_HEAD_GB} GB'",
        ]
        # task requests replacing the pipeline's own (chains.task_resources); withName wins over the pipeline's
        # withLabel, and the limits above still apply
        lines.append("process {")
        for task in settings["task_resources"]:
            if "with_name" in task:
                lines.append(f"  withName: '{task['with_name']}' {{")
            else:
                lines.append(f"  withLabel: '{task['with_label']}' {{")
            if "memory_mb" in task:
                lines.append(f"    memory = {{ {task['memory_mb']}.MB * task.attempt }}")
            if "time_h" in task:
                lines.append(f"    time = {task['time_h']}.h")
            lines.append("  }")
        lines.append("}")
        Path(output.nextflow_config).write_text("\n".join(lines) + "\n")


rule make_lastz_chains:
    input:
        target=f"{OUT}/04_{{reference}}.2bit",
        query=f"{OUT}/04_{QUERY}.2bit",
        params=rules.make_lastz_chains_settings.output.params,
        nextflow_config=rules.make_lastz_chains_settings.output.nextflow_config,
    output:
        f"{OUT}/05_{{reference}}_vs_{QUERY}.chain.gz",
    wildcard_constraints:
        reference="|".join(REFERENCES),
    params:
        folder=lambda wildcards: os.path.abspath(f"{OUT}/05_{wildcards.reference}_chains"),
        finish=lambda wildcards: finish_chains(wildcards.reference),
        pipeline=MAKE_LASTZ_CHAINS_DIR,
        image=container_image("make_lastz_chains"),
        nextflow_home=TOOLS_DIR / "nextflow_home",
        guard=heavy_guard("make_lastz_chains"),
    log:
        f"{LOGS}/05_{{reference}}_make_lastz_chains.log",
    threads: CHAINS_THREADS
    retries: config["chains"][f"retries_{DATASET}"]
    resources:
        mem_mb=CHAINS_MEM_GB * 1000,
        runtime=int(config["chains"][f"runtime_h_{DATASET}"] * 60),  # whole minutes for SLURM
        slurm_partition=config["chains"][f"partition_{DATASET}"],
    shell:
        # cd into the run folder: Nextflow writes .nextflow.log and its cache there; -resume reuses finished jobs
        "{params.guard}"
        "(test -d {params.pipeline} || {{ echo 'make_lastz_chains pipeline missing: run scripts/fetch_containers.sh';"
        " exit 1; }};"
        " test -e {params.image} || {{ echo 'container image {params.image} missing: run scripts/fetch_containers.sh';"
        " exit 1; }};"
        " cd {params.folder} && NXF_HOME={params.nextflow_home} NXF_CONTAINER_IMAGE={params.image}"
        " NXF_OPTS='-Xms1g -Xmx4g' nextflow run {params.pipeline}/main.nf"
        " -params-file $(basename {input.params}) -c $(basename {input.nextflow_config})"
        " -profile apptainer,local -w work -resume) > {log} 2>&1"
        " && {params.finish} {output} >> {log} 2>&1"
