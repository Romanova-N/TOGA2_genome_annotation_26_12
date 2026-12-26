# Step 06: TOGA2 per reference. First SpliceAI splice-site predictions for the query (toga2.py spliceai, once), then
# toga2.py run with each reference: C. siamensis = setting S1, A. mississippiensis = setting S2; both are combined
# into setting S3 in step 07.
# Inputs: step 04 (2bit files, prepare-input files incl. reference-specific CESAR2 profiles), step 05 (chains).
# TOGA2 runs in its container with Nextflow's local executor: on the server each TOGA2 command is one SLURM job on
# one node (toga2.threads_full / mem_gb_full), on the Mac VM it gets the local budget. Small Nextflow settings files
# cap TOGA2's parallel jobs at exactly that job's CPUs and memory.
# Tool parameters are TOGA2 defaults unless config/params.yaml says otherwise.
# SpliceAI checks (TOGA2 hides failures to read the tracks; docs/notes.md 2026-12-09): before the TOGA2 runs, the tracks
# are read the way TOGA2 reads them (full data: stops if that fails); after each run, the splice sites in TOGA2's exon
# table are counted by SpliceAI probability (results/tables/<dataset>/06_*_spliceai_*.tsv).

SPLICEAI_TRACKS = ["spliceAiDonorPlus", "spliceAiDonorMinus", "spliceAiAcceptorPlus", "spliceAiAcceptorMinus"]
if DATASET == "mock":
    TOGA2_THREADS = config["resources"]["local"]["threads"]
    TOGA2_MEM_GB = config["resources"]["local"]["mem_mb"] // 1000
    TOGA2_ALIGNMENT_CLASS_MEM_GB = {}
    TOGA2_RESUME_THREADS = TOGA2_THREADS
    TOGA2_RESUME_MEM_GB = TOGA2_MEM_GB
else:
    TOGA2_THREADS = config["toga2"]["threads_full"]
    TOGA2_MEM_GB = config["toga2"]["mem_gb_full"]
    TOGA2_ALIGNMENT_CLASS_MEM_GB = config["toga2"]["alignment_class_mem_gb_full"]
    TOGA2_RESUME_THREADS = config["toga2"]["resume_threads_full"]
    TOGA2_RESUME_MEM_GB = config["toga2"]["resume_mem_gb_full"]

# Mode resume_toga2_alignment: after a TOGA2 run that stopped because some CESAR alignment batches failed, rerun only
# those batches (TOGA2 lists them in the newest logs/failed_batches_*.tsv of its output folder), keep the finished
# ones, and continue from there. Only for a rerun with the same inputs: the finished batches are not recomputed.
# Shell globals, not rule params: the next normal run must not count the mode as a change and rerun TOGA2.
# TOGA2 2.0.12 bug: its resume opens the job list of every memory class, also of classes without jobs (no file
# written), and stops; an empty file for each missing list adds no jobs (the normal run skips missing lists).
# The resume job is smaller (toga2.resume_threads_full / resume_mem_gb_full) and uses the Nextflow settings for that
# size, in the subfolder resume/ of the settings folder.
if RESUME_TOGA2_ALIGNMENT:
    TOGA2_RUN_THREADS = TOGA2_RESUME_THREADS
    TOGA2_RUN_MEM_GB = TOGA2_RESUME_MEM_GB
    TOGA2_CONFIG_SUBFOLDER = "/resume"
    TOGA2_RESUME_BATCHES = (
        "failed=$(ls -t $out/logs/failed_batches_*.tsv | head -n 1); "
        'batches=$(grep "^ALIGNMENT" $failed | cut -f 2 | sed "s/batch//g") '
        '|| { echo "resume_toga2_alignment: no failed alignment batches listed in $failed" >&2; exit 1; }; '
        "for list in $(cut -f 1 $out/tmp/cesar_alignment_jobs/joblist_description.tsv); do "
        "[[ -e $list ]] || touch $list; done; "
    )
    TOGA2_RESUME_ARGS = " --resume_from alignment --selected_alignment_batches $batches"
else:
    TOGA2_RUN_THREADS = TOGA2_THREADS
    TOGA2_RUN_MEM_GB = TOGA2_MEM_GB
    TOGA2_CONFIG_SUBFOLDER = ""
    TOGA2_RESUME_BATCHES = ""
    TOGA2_RESUME_ARGS = ""


rule step06:
    input:
        [f"{OUT}/06_{g}_toga2/query_annotation.bed" for g in REFERENCES],
        [f"{TABLES}/06_{g}_spliceai_support.tsv" for g in REFERENCES],


rule toga2_nextflow_config:
    """Nextflow settings for TOGA2's parallel steps (toga2.py run): one file per step, as TOGA2 expects in
    --nextflow_config_dir. Each caps the whole step at the CPUs and memory of the TOGA2 job, except alignment memory
    classes with their own share (TOGA2 runs the alignment classes at the same time, one Nextflow each).
    The same files for the smaller job of mode resume_toga2_alignment in the subfolder resume/ (TOGA2 reads only
    the files it expects by name, so it ignores the subfolder)."""
    output:
        directory(f"{OUT}/06_toga2_nextflow_config"),
    params:
        bins=config["toga2"]["memory_bins"].split(","),
        hours=config["toga2"]["max_parallel_time_h"],
        class_mem=TOGA2_ALIGNMENT_CLASS_MEM_GB,
    run:
        folder = Path(output[0])
        job_sizes = [
            (folder, TOGA2_THREADS, TOGA2_MEM_GB),
            (folder / "resume", TOGA2_RESUME_THREADS, TOGA2_RESUME_MEM_GB),
        ]
        for subfolder, cpus, memory in job_sizes:
            subfolder.mkdir(parents=True)
            # (memory per job: TOGA2's own values, 3 GB for preprocessing/orthology, the bin cap for alignment;
            #  memory for all jobs of the step together, never more than the TOGA2 job has)
            job_settings = {"preprocessing": (3, memory), "orthology": (3, memory)}
            for b in params.bins:
                job_settings[f"alignment_{b}"] = (int(b), min(params.class_mem.get(int(b), memory), memory))
            for step, (job_memory, step_memory) in job_settings.items():
                (subfolder / f"{step}.config").write_text(
                    "process.executor = 'local'\n"
                    f"process.memory = '{job_memory} GB'\n"
                    "process.cpus = 1\n"
                    f"process.time = '{params.hours}h'\n"
                    f"executor.cpus = {cpus}\n"
                    f"executor.memory = '{step_memory} GB'\n"
                )


# TOGA2 container with the TensorFlow threads per SpliceAI job (each job is one Nextflow task). Not a rule param:
# Snakemake would rerun the rule whenever the command text changes (e.g. other bind folders on another machine).
TOGA2_SPLICEAI = container(
    "toga2",
    {
        "NXF_HOME": TOOLS_DIR / "nextflow_home",
        "TF_NUM_INTRAOP_THREADS": config["spliceai"]["tensorflow_threads"],
        "TF_NUM_INTEROP_THREADS": 1,
    },
)


rule toga2_spliceai:
    input:
        twobit=f"{OUT}/04_{QUERY}.2bit",
    output:
        [f"{OUT}/06_{QUERY}_spliceai/{track}.bw" for track in SPLICEAI_TRACKS],
    params:
        folder=f"{OUT}/06_{QUERY}_spliceai",
        jobs=config["spliceai"][f"jobs_{DATASET}"],
        memory=config["spliceai"][f"memory_limit_gb_{DATASET}"],
        guard=heavy_guard("toga2_spliceai"),
    log:
        f"{LOGS}/06_{QUERY}_toga2_spliceai.log",
    threads: TOGA2_THREADS
    resources:
        mem_mb=TOGA2_MEM_GB * 1000,
        runtime=4 * 60 if DATASET == "mock" else 24 * 60,
        slurm_partition=config["server"]["partition_node"],
    shell:
        # No -nc here: with a config file but no --nextflow_exec_script, toga2.py spliceai (2.0.12) starts
        # 'nextflow None' and no job runs (mock, 2026-12-09). Its own config (local executor, 1 CPU and
        # --memory_limit per job) is used; Nextflow's local executor stays within the job's CPUs and memory.
        "{params.guard}({TOGA2_SPLICEAI} {TOGA2_PY} spliceai --query_2bit {input.twobit} -o {params.folder}"
        " -j {params.jobs} --memory_limit {params.memory} -s local) > {log} 2>&1"


rule toga2_spliceai_check:
    """Before TOGA2: can TOGA2 read the SpliceAI tracks (it hides read failures)? Full data: stops if not.
    Mode no_spliceai_check: writes "not checked" only (SPLICEAI_CHECK_SKIP, see the Snakefile)."""
    input:
        tracks=rules.toga2_spliceai.output,
        sizes=f"{OUT}/07_{QUERY}_sequence_sizes.tsv",
    output:
        f"{TABLES}/06_{QUERY}_spliceai_track_check.tsv",
    params:
        folder=f"{OUT}/06_{QUERY}_spliceai",
        n_sequences=config["spliceai"]["check_sequences"],
        min_prob=config["spliceai"]["check_min_prob"],
        stop="--stop-if-unreadable" if DATASET == "full" else "",
    resources:
        mem_mb=4000,
        runtime=60,
    shell:
        "python scripts/06_check_spliceai_tracks.py --dataset {DATASET} --spliceai-dir {params.folder}"
        " --sizes {input.sizes} --n-sequences {params.n_sequences} --min-prob {params.min_prob}"
        " --bigwigtowig \"{TOGA2} bigWigToWig\" --out-table {output} {params.stop} {SPLICEAI_CHECK_SKIP}"


rule toga2_spliceai_support:
    """After TOGA2: how many splice sites in its exon table carry a SpliceAI probability (0 = SpliceAI not used)."""
    input:
        f"{OUT}/06_{{reference}}_toga2/meta/exon_meta.tsv.gz",
    output:
        f"{TABLES}/06_{{reference}}_spliceai_support.tsv",
    wildcard_constraints:
        reference="|".join(REFERENCES),
    resources:
        mem_mb=4000,
        runtime=30,
    shell:
        "python scripts/06_spliceai_support.py --dataset {DATASET} --reference {wildcards.reference}"
        " --exon-meta {input} --out-table {output}"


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
        spliceai_check=rules.toga2_spliceai_check.output,
        nextflow_config=rules.toga2_nextflow_config.output[0],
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
            for key in ["ref_2bit", "query_2bit", "chains", "transcripts", "isoforms", "u12", "profiles",
                        "nextflow_config"]
        },
        folder=f"{OUT}/06_{{reference}}_toga2",
        spliceai_folder=lambda wildcards: os.path.abspath(f"{OUT}/06_{QUERY}_spliceai"),
        min_chain_score=config["toga2"]["min_chain_score"],
        min_orthologous_score=config["toga2"]["min_orthologous_chain_score"],
        bins=config["toga2"]["memory_bins"],
        jobs_per_bin=config["toga2"]["jobs_per_bin"],
        cesar_memory=config["toga2"]["cesar_memory_limit_gb"],
        hours=config["toga2"]["max_parallel_time_h"],
        # non-canonical U12 acceptors: the equiprobable profile from prepare-input (TOGA2 developers since v2.0.8)
        u12_acceptor=lambda wildcards, input: os.path.abspath(
            f"{input.profiles}/{config['toga2']['cesar_non_canon_u12_acceptor']}"
        ),
        project=lambda wildcards: f"{wildcards.reference.split('_')[0]}_{DATASET}",
        guard=heavy_guard("toga2_run"),
    log:
        f"{LOGS}/06_{{reference}}_toga2_run.log",
    threads: TOGA2_RUN_THREADS
    resources:
        mem_mb=TOGA2_RUN_MEM_GB * 1000,
        runtime=12 * 60 if DATASET == "mock" else 24 * 60,
        slurm_partition=config["server"]["partition_node"],
    shell:
        # --local_tmp: temporary files inside the output folder, not in $TMPDIR (small on cluster nodes)
        # out: used by mode resume_toga2_alignment (TOGA2_RESUME_BATCHES)
        "{params.guard}out={params.folder}; {TOGA2_RESUME_BATCHES}({TOGA2} {TOGA2_PY} run"
        " --ref_2bit {params.abs[ref_2bit]} --query_2bit {params.abs[query_2bit]} --chain_file {params.abs[chains]}"
        " --ref_annotation {params.abs[transcripts]} -i {params.abs[isoforms]} -u12 {params.abs[u12]}"
        " --cesar_profile_dir {params.abs[profiles]} --cesar_non_canon_u12_acceptor {params.u12_acceptor}"
        " -sai {params.spliceai_folder}"
        " -mcs {params.min_chain_score} -minscore {params.min_orthologous_score}"
        " -b {params.bins} -jb {params.jobs_per_bin} -ml {params.cesar_memory} -max_t {params.hours}"
        " -c local -nc {params.abs[nextflow_config]}{TOGA2_CONFIG_SUBFOLDER}"
        " -o {params.folder} -name {params.project} --local_tmp -v{TOGA2_RESUME_ARGS}) > {log} 2>&1"
