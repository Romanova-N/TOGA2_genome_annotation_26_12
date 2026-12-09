# Step 06: TOGA2 per reference. First SpliceAI splice-site predictions for the query (toga2.py spliceai, once), then
# toga2.py run with each reference: C. siamensis = setting S1; alligator = intermediate input for S2 (step 07).
# Inputs: step 04 (2bit files, prepare-input files incl. reference-specific CESAR2 profiles), step 05 (chains).
# TOGA2 runs its parallel jobs through Nextflow: 'local' (Mac) or 'slurm' (server), set in config/params.yaml
# (toga2.executor). With 'local', a small Nextflow configuration caps them at the Mac budget (threads, memory).
# Tool parameters are TOGA2 defaults unless config/params.yaml says otherwise.

SPLICEAI_TRACKS = ["spliceAiDonorPlus", "spliceAiDonorMinus", "spliceAiAcceptorPlus", "spliceAiAcceptorMinus"]
TOGA2_LOCAL = config["toga2"]["executor"] == "local"


rule step06:
    input:
        [f"{OUT}/06_{g}_toga2/query_annotation.bed" for g in REFERENCES],


rule toga2_spliceai:
    input:
        f"{OUT}/04_{QUERY}.2bit",
    output:
        [f"{OUT}/06_{QUERY}_spliceai/{track}.bw" for track in SPLICEAI_TRACKS],
    params:
        folder=f"{OUT}/06_{QUERY}_spliceai",
        jobs=config["spliceai"][f"jobs_{DATASET}"],
        memory=config["spliceai"][f"memory_limit_gb_{DATASET}"],
        tf_threads=config["spliceai"]["tensorflow_threads"],
        executor=config["toga2"]["executor"],
        queue=config["toga2"]["cluster_queue"],
        guard=heavy_guard("toga2_spliceai"),
    log:
        f"{LOGS}/06_{QUERY}_toga2_spliceai.log",
    threads: 8
    resources:
        mem_mb=8000,
        runtime=4 * 60 if DATASET == "mock" else 5 * 24 * 60,
    shell:
        # TF_NUM_*_THREADS: CPU threads per SpliceAI (TensorFlow) job; each job is one Nextflow task
        "{params.guard}({TOGA2_ENV} export TF_NUM_INTRAOP_THREADS={params.tf_threads} TF_NUM_INTEROP_THREADS=1;"
        " python {TOOLS[TOGA2_DIR]}/toga2.py spliceai --query_2bit {input} -o {params.folder}"
        " -j {params.jobs} --memory_limit {params.memory} -s {params.executor} -q {params.queue}) > {log} 2>&1"


rule toga2_nextflow_local_config:
    """Nextflow settings for TOGA2's parallel steps on the Mac: one config file per step, as TOGA2 expects in
    --nextflow_config_dir; each caps the whole step at the local budget (threads, memory)."""
    output:
        directory(f"{OUT}/06_toga2_nextflow_local_config"),
    params:
        bins=config["toga2"]["memory_bins"].split(","),
        cpus=config["resources"]["local"]["threads"],
        memory_gb=config["resources"]["local"]["mem_mb"] // 1000,
        hours=config["toga2"]["max_parallel_time_h"],
    run:
        folder = Path(output[0])
        folder.mkdir(parents=True)
        # memory per job: TOGA2's own values (3 GB for preprocessing/orthology, the bin cap for alignment)
        job_memory = {"preprocessing": 3, "orthology": 3} | {f"alignment_{b}": int(b) for b in params.bins}
        for step, memory in job_memory.items():
            (folder / f"{step}.config").write_text(
                "process.executor = 'local'\n"
                f"process.memory = '{memory} GB'\n"
                "process.cpus = 1\n"
                f"process.time = '{params.hours}h'\n"
                f"executor.cpus = {params.cpus}\n"
                f"executor.memory = '{params.memory_gb} GB'\n"
            )


rule toga2_run:
    input:
        ref_2bit=f"{OUT}/04_{{reference}}.2bit",
        query_2bit=f"{OUT}/04_{QUERY}.2bit",
        chains=f"{OUT}/05_{{reference}}_vs_{QUERY}.chain.gz",
        transcripts=f"{OUT}/04_{{reference}}_toga2_input/toga.transcripts.bed",
        isoforms=f"{OUT}/04_{{reference}}_toga2_input/toga.isoforms.tsv",
        u12=f"{OUT}/04_{{reference}}_toga2_input/toga.U12introns.bed",
        profiles=f"{OUT}/04_{{reference}}_toga2_input/CESAR2.0_profiles",
        spliceai=rules.toga2_spliceai.output,
        nextflow_config=rules.toga2_nextflow_local_config.output if TOGA2_LOCAL else [],
    output:
        bed=f"{OUT}/06_{{reference}}_toga2/query_annotation.bed",
        genes=f"{OUT}/06_{{reference}}_toga2/query_genes.tsv",
        loss=f"{OUT}/06_{{reference}}_toga2/loss_summary.tsv",
        orthology=f"{OUT}/06_{{reference}}_toga2/orthology_classification.tsv",
        protein=f"{OUT}/06_{{reference}}_toga2/protein.fa.gz",
        nucleotide=f"{OUT}/06_{{reference}}_toga2/nucleotide.fa.gz",
        exon_meta=f"{OUT}/06_{{reference}}_toga2/meta/exon_meta.tsv.gz",
        summary=f"{OUT}/06_{{reference}}_toga2/summary.txt",
    wildcard_constraints:
        reference="|".join(REFERENCES),
    params:
        # absolute paths throughout: CESAR (run by TOGA2) reads the profiles relative to its own folder otherwise
        abs=lambda wildcards, input: {
            key: os.path.abspath(input[key])
            for key in ["ref_2bit", "query_2bit", "chains", "transcripts", "isoforms", "u12", "profiles"]
        },
        folder=f"{OUT}/06_{{reference}}_toga2",
        spliceai_folder=lambda wildcards: os.path.abspath(f"{OUT}/06_{QUERY}_spliceai"),
        executor=config["toga2"]["executor"],
        queue=config["toga2"]["cluster_queue"],
        nextflow_config=lambda wildcards, input: f"-nc {os.path.abspath(input.nextflow_config[0])}" if TOGA2_LOCAL else "",
        min_chain_score=config["toga2"]["min_chain_score"],
        min_orthologous_score=config["toga2"]["min_orthologous_chain_score"],
        bins=config["toga2"]["memory_bins"],
        jobs_per_bin=config["toga2"]["jobs_per_bin"],
        cesar_memory=config["toga2"]["cesar_memory_limit_gb"],
        hours=config["toga2"]["max_parallel_time_h"],
        project=lambda wildcards: f"{wildcards.reference.split('_')[0]}_{DATASET}",
        guard=heavy_guard("toga2_run"),
    log:
        f"{LOGS}/06_{{reference}}_toga2_run.log",
    threads: 4
    resources:
        mem_mb=16000,
        runtime=12 * 60 if DATASET == "mock" else 7 * 24 * 60,
    shell:
        # --local_tmp: temporary files inside the output folder, not in $TMPDIR (small on cluster nodes)
        "{params.guard}({TOGA2_ENV} python {TOOLS[TOGA2_DIR]}/toga2.py run"
        " --ref_2bit {params.abs[ref_2bit]} --query_2bit {params.abs[query_2bit]} --chain_file {params.abs[chains]}"
        " --ref_annotation {params.abs[transcripts]} -i {params.abs[isoforms]} -u12 {params.abs[u12]}"
        " --cesar_profile_dir {params.abs[profiles]} -sai {params.spliceai_folder}"
        " -mcs {params.min_chain_score} -minscore {params.min_orthologous_score}"
        " -b {params.bins} -jb {params.jobs_per_bin} -ml {params.cesar_memory} -max_t {params.hours}"
        " -c {params.executor} -q {params.queue} {params.nextflow_config}"
        " -o {params.folder} -name {params.project} --local_tmp -v) > {log} 2>&1"
