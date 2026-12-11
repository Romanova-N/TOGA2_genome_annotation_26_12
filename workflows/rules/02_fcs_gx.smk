# Step 02 (optional, mode with_fcs): contamination screen of the query assembly with NCBI FCS-GX (report only;
# nothing is removed, and no later step depends on it). Server only (container 'fcs_gx'): the database (~470 GiB)
# must fit in memory (big-memory node, also for the mock run). The owner reviews the report before any cleaning
# (HANDOFF.md). Heavy on the full data: starts only through scripts/run_workflow.sh (confirmation).
# Database folder: FCS_GX_DB_DIR in ~/refs.env (contains all.gxi, all.gxs, ...; see the FCS-GX quickstart).


rule step02:
    input:
        f"{TABLES}/02_fcs_gx_hits.tsv",


rule fcs_gx:
    input:
        lambda wildcards: genome_fasta(QUERY),
    output:
        report=f"{OUT}/02_fcs_gx/02_{QUERY}_genome.{config['fcs_gx']['tax_id']}.fcs_gx_report.txt",
        taxonomy=f"{OUT}/02_fcs_gx/02_{QUERY}_genome.{config['fcs_gx']['tax_id']}.taxonomy.rpt",
    params:
        folder=f"{OUT}/02_fcs_gx",
        # FCS-GX names its reports after the input file: a link with a fixed name keeps them predictable
        link=f"{OUT}/02_fcs_gx/02_{QUERY}_genome.fa",
        database=lambda wildcards: f"{read_refs(['FCS_GX_DB_DIR'])['FCS_GX_DB_DIR']}/{config['fcs_gx']['database_name']}",
        tax_id=config["fcs_gx"]["tax_id"],
        guard=heavy_guard("fcs_gx"),
    log:
        f"{LOGS}/02_{QUERY}_fcs_gx.log",
    threads: 48
    resources:
        mem_mb=512 * 1024,
        runtime=2 * 60 if DATASET == "mock" else 8 * 60,
        slurm_partition=config["server"]["partition_memory"],
    shell:
        "{params.guard}"
        "mkdir -p {params.folder} && ln -sf $(realpath {input}) {params.link} &&"
        " {FCS_GX} run_gx.py --fasta {params.link} --out-dir {params.folder} --gx-db {params.database}"
        " --tax-id {params.tax_id} > {log} 2>&1"


rule fcs_gx_summary:
    input:
        rules.fcs_gx.output.report,
    output:
        f"{TABLES}/02_fcs_gx_hits.tsv",
    shell:
        "python scripts/02_fcs_gx_summary.py --dataset {DATASET} --report {input} --out {output}"
