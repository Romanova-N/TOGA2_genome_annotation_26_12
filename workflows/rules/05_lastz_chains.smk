# Step 05: genome alignment chains with make_lastz_chains v3.1.7, each reference vs the query.
# make_lastz_chains is a Nextflow pipeline (code in tools/, cloned by scripts/fetch_containers.sh); every step runs in
# the make_lastz_chains container. Its jobs run locally (Mac VM) or as SLURM jobs (server): chains.executor in
# config/params.yaml. Alignment parameters: the tool's defaults, written out in config/params.yaml
# (chains.pipeline_parameters), because v3.1.7 keeps them only in its example params file.
# Inputs are the step 04 2bit files (names without dots).
# The Nextflow head process is light and runs where Snakemake runs (localrule): on the server inside tmux on the
# login node, so it is not limited by a SLURM job's time limit. A rerun continues where it stopped (-resume).

localrules:
    make_lastz_chains,
    make_lastz_chains_settings,


def chain_label(genome_id):
    """Short name without dots for make_lastz_chains file names."""
    return genome_id.replace(".", "_")


rule step05:
    input:
        [f"{OUT}/05_{g}_vs_{QUERY}.chain.gz" for g in REFERENCES],


rule make_lastz_chains_settings:
    """Pipeline parameters (params.json) and the Nextflow settings for this machine (nextflow.config)."""
    input:
        target=f"{OUT}/04_{{reference}}.2bit",
        query=f"{OUT}/04_{QUERY}.2bit",
    output:
        params=f"{OUT}/05_{{reference}}_chains/05_params.json",
        nextflow_config=f"{OUT}/05_{{reference}}_chains/05_nextflow.config",
    wildcard_constraints:
        reference="|".join(REFERENCES),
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
        Path(output.params).write_text(json.dumps(pipeline_params, indent=2) + "\n")

        # Requests above these limits are lowered to them (Nextflow resourceLimits), including retries with more
        # memory. Mock: small limits, so several of the tiny jobs run at once within the local budget.
        limits = settings["task_limits_mock"] if DATASET == "mock" else settings["task_limits_full"]
        lines = [
            f"apptainer.runOptions = '--bind {CONTAINER_BINDS}'",
            "process.resourceLimits = ["
            f"cpus: {limits['cpus']}, memory: {limits['memory_gb']}.GB, time: {limits['time_h']}.h]",
        ]
        if settings["executor"] == "local":
            local = config["resources"]["local"]
            lines += [f"executor.cpus = {local['threads']}", f"executor.memory = '{local['mem_mb'] // 1000} GB'"]
        else:
            if settings["cluster_queue"]:
                lines.append(f"process.queue = '{settings['cluster_queue']}'")
            # the pipeline's own SLURM options, plus the project account if one is set (SLURM_ACCOUNT in refs.env)
            options = "--signal=USR2@180 --export=ALL,SLURM_SKIP_EPILOG=1"
            account = read_optional_refs(["SLURM_ACCOUNT"]).get("SLURM_ACCOUNT")
            if account:
                options += f" --account={account}"
            lines.append(f"process.clusterOptions = '{options}'")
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
        final=lambda wildcards: os.path.abspath(
            f"{OUT}/05_{wildcards.reference}_chains/results/07_final/"
            f"{chain_label(wildcards.reference)}.{chain_label(QUERY)}.allfilled.chain.gz"
        ),
        pipeline=MAKE_LASTZ_CHAINS_DIR,
        image=container_image("make_lastz_chains"),
        profile=f"apptainer,{config['chains']['executor']}",
        nextflow_home=TOOLS_DIR / "nextflow_home",
        guard=heavy_guard("make_lastz_chains"),
    log:
        f"{LOGS}/05_{{reference}}_make_lastz_chains.log",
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
        " -profile {params.profile} -w work -resume) > {log} 2>&1"
        " && cp {params.final} {output}"
