# Step 08: annotation QC, the same way for every annotation: S1 (TOGA2, C. siamensis), S2 (TOGA2, alligator),
# S3 (TOGA2, both integrated) and
# the 7 RefSeq crocodilian annotations (mock: their 500-gene samples from step 00).
#   1. one protein per gene (longest) + gene structure statistics (scripts/08_prepare_proteome.py)
#   2. BUSCO protein mode (lineage from config/params.yaml), offline, with the downloaded lineage
#   3. OMArk (OMAmer search against the OMAmer database, then OMArk)
#   4. BUSCO genome mode on the query assembly (upper bound for the annotation)
#   5. one table: results/tables/<dataset>/08_annotation_qc.tsv (scripts/08_qc_summary.py)
# BUSCO and OMArk run in their containers. BUSCO runs offline and without usage statistics; OMArk needs the NCBI
# taxonomy once (rule omark_taxonomy: downloaded on the host, read into ete3's database inside the omark container).

COMPARISONS = genomes_with_role(GENOME_SHEET, "comparison")
# mode only_s1: S1 and the comparisons only (RUN_SETTINGS, Snakefile)
ANNOTATIONS = RUN_SETTINGS + COMPARISONS
DATABASES = read_refs(["BUSCO_DOWNLOADS_DIR", "OMAMER_DB"])
BUSCO_LINEAGE = config["busco"]["lineage"]
BUSCO_LINEAGE_DIR = f"{DATABASES['BUSCO_DOWNLOADS_DIR']}/lineages/{BUSCO_LINEAGE}"


def refseq_files(genome_id):
    """Protein FASTA and GFF3 of a RefSeq comparison annotation: mock sample (step 00) or downloaded files."""
    if DATASET == "mock":
        return {
            "proteins": f"data/interim/00_mock/00_{genome_id}_sample_proteins.faa",
            "gff": f"data/interim/00_mock/00_{genome_id}_sample_annotation.gff",
        }
    return {"proteins": str(raw_file(genome_id, "_protein.faa.gz")), "gff": str(raw_file(genome_id, "_genomic.gff.gz"))}


rule step08:
    input:
        f"{TABLES}/08_annotation_qc.tsv",


rule step08_comparisons:
    """The QC parts that need no TOGA2 result: RefSeq comparison annotations and BUSCO genome mode of the query."""
    input:
        [f"{OUT}/08_busco/{a}/short_summary.specific.{BUSCO_LINEAGE}.{a}.json" for a in COMPARISONS],
        [f"{OUT}/08_omark/{a}/{a}.sum" for a in COMPARISONS],
        f"{OUT}/08_busco/{QUERY}_genome/short_summary.specific.{BUSCO_LINEAGE}.{QUERY}_genome.json",


rule prepare_proteome_toga2:
    input:
        proteins=lambda wildcards: f"{setting_folder(wildcards.setting)}/protein.fa.gz",
        genes=lambda wildcards: f"{setting_folder(wildcards.setting)}/query_genes.tsv",
        bed=lambda wildcards: f"{setting_folder(wildcards.setting)}/query_annotation.bed",
    output:
        faa=f"{OUT}/08_{{setting}}_proteins.faa",
        stats=f"{OUT}/08_{{setting}}_structure.tsv",
    wildcard_constraints:
        setting="|".join(SETTINGS),
    params:
        classes=config["proteome"]["toga2_classes"],
    resources:
        mem_mb=4000,
    shell:
        "python scripts/08_prepare_proteome.py --dataset {DATASET} --annotation-id {wildcards.setting} --kind toga2"
        " --proteins {input.proteins} --genes {input.genes} --bed {input.bed} --toga2-classes {params.classes}"
        " --out-faa {output.faa} --out-stats {output.stats}"


rule prepare_proteome_refseq:
    input:
        unpack(lambda wildcards: refseq_files(wildcards.genome)),
    output:
        faa=f"{OUT}/08_{{genome}}_proteins.faa",
        stats=f"{OUT}/08_{{genome}}_structure.tsv",
    wildcard_constraints:
        genome="|".join(COMPARISONS),
    resources:
        mem_mb=8000,
    shell:
        "python scripts/08_prepare_proteome.py --dataset {DATASET} --annotation-id {wildcards.genome} --kind refseq"
        " --proteins {input.proteins} --gff {input.gff} --out-faa {output.faa} --out-stats {output.stats}"


rule busco_proteins:
    input:
        f"{OUT}/08_{{annotation}}_proteins.faa",
    output:
        f"{OUT}/08_busco/{{annotation}}/short_summary.specific.{BUSCO_LINEAGE}.{{annotation}}.json",
    params:
        out_path=f"{OUT}/08_busco",
        lineage=BUSCO_LINEAGE_DIR,
        downloads=DATABASES["BUSCO_DOWNLOADS_DIR"],
    log:
        f"{LOGS}/08_{{annotation}}_busco_proteins.log",
    threads: 8
    resources:
        # full data: all 7 RefSeq proteome jobs were killed at 8 GB (2026-12-13, one large BUSCO gene model)
        mem_mb=8000 if DATASET == "mock" else 32000,
        runtime=60 if DATASET == "mock" else 12 * 60,
    shell:
        # --opt-out-run-stats: BUSCO 6 otherwise sends anonymous usage statistics to its developers at the end
        "{BUSCO} busco -i {input} -m proteins -l {params.lineage} --offline --download_path {params.downloads}"
        " --opt-out-run-stats -o {wildcards.annotation}"
        " --out_path {params.out_path} -c {threads} -f > {log} 2>&1"


rule busco_genome:
    input:
        lambda wildcards: genome_fasta(QUERY),
    output:
        f"{OUT}/08_busco/{QUERY}_genome/short_summary.specific.{BUSCO_LINEAGE}.{QUERY}_genome.json",
    params:
        out_path=f"{OUT}/08_busco",
        lineage=BUSCO_LINEAGE_DIR,
        downloads=DATABASES["BUSCO_DOWNLOADS_DIR"],
        name=f"{QUERY}_genome",
    log:
        f"{LOGS}/08_{QUERY}_busco_genome.log",
    threads: 8
    resources:
        # full data: memory not measured; 24 h (estimate: hours) so the job also fits the account's CPU-minute
        # limit if the server counts memory as CPUs
        mem_mb=16000 if DATASET == "mock" else 96000,
        runtime=4 * 60 if DATASET == "mock" else 24 * 60,
    shell:
        # BUSCO reads plain FASTA only: a .gz input is unpacked into the output folder first
        "mkdir -p {params.out_path}; input={input};"
        " if [[ {input} == *.gz ]]; then gzip -dc {input} > {params.out_path}/{params.name}.fa;"
        " input={params.out_path}/{params.name}.fa; fi;"
        " {BUSCO} busco -i $input -m genome -l {params.lineage} --offline --download_path {params.downloads}"
        " --opt-out-run-stats -o {params.name}"
        " --out_path {params.out_path} -c {threads} -f > {log} 2>&1;"
        " status=$?; rm -f {params.out_path}/{params.name}.fa; exit $status"


rule omark_taxonomy:
    """OMArk reads the NCBI taxonomy through ete3 (~/.etetoolkit/taxa.sqlite). Built once here from a downloaded,
    md5-checked NCBI taxonomy dump, so parallel OMArk jobs do not all download it at the same time.
    The dump is kept in a download folder that is not a rule output: an interrupted download resumes on the next run
    instead of being deleted."""
    output:
        f"{OUT}/08_omark/ncbi_taxonomy_ready.txt",
    params:
        url="https://ftp.ncbi.nlm.nih.gov/pub/taxonomy/taxdump.tar.gz",
        folder=f"{OUT}/08_omark/download",
        ready=lambda wildcards, output: os.path.abspath(output[0]),
    log:
        f"{LOGS}/08_omark_taxonomy.log",
    resources:
        mem_mb=4000,
    shell:
        # md5 first; download (or resume) only while the local file does not match it. ete3 writes temporary tables
        # into the current folder: run inside the download folder.
        "(mkdir -p {params.folder} && cd {params.folder}"
        " && curl -sS --retry 10 --retry-all-errors {params.url}.md5 | cut -d' ' -f1 > ncbi_taxdump.tar.gz.md5"
        " && check='import hashlib, os, sys; f = \"ncbi_taxdump.tar.gz\";"
        " sys.exit(0 if os.path.exists(f) and hashlib.md5(open(f, \"rb\").read()).hexdigest()"
        " == open(f + \".md5\").read().strip() else 1)'"
        " && (python -c \"$check\" || curl -sS --retry 10 --retry-all-errors --retry-delay 10 -C -"
        " -o ncbi_taxdump.tar.gz {params.url})"
        " && python -c \"$check\""
        " && {OMARK} python -c 'import ete3; ete3.NCBITaxa(taxdump_file=\"ncbi_taxdump.tar.gz\")'"
        " && echo \"NCBI taxonomy dump downloaded $(date +%F), md5 $(cat ncbi_taxdump.tar.gz.md5);"
        " ete3 database $HOME/.etetoolkit/taxa.sqlite\" > {params.ready}) > {log} 2>&1"


rule omark:
    input:
        proteins=f"{OUT}/08_{{annotation}}_proteins.faa",
        taxonomy=rules.omark_taxonomy.output,
    output:
        search=f"{OUT}/08_omark/{{annotation}}.omamer",
        summary=f"{OUT}/08_omark/{{annotation}}/{{annotation}}.sum",
    params:
        database=DATABASES["OMAMER_DB"],
        folder=f"{OUT}/08_omark/{{annotation}}",
    log:
        f"{LOGS}/08_{{annotation}}_omark.log",
    threads: 8
    resources:
        mem_mb=20000,
        runtime=2 * 60 if DATASET == "mock" else 12 * 60,
    shell:
        "({OMARK} omamer search --db {params.database} --query {input.proteins} --out {output.search}"
        " --nthreads {threads}"
        " && {OMARK} omark -f {output.search} -d {params.database} -o {params.folder}) > {log} 2>&1"


rule qc_summary:
    input:
        structure=[f"{OUT}/08_{a}_structure.tsv" for a in ANNOTATIONS],
        busco=[f"{OUT}/08_busco/{a}/short_summary.specific.{BUSCO_LINEAGE}.{a}.json" for a in ANNOTATIONS],
        busco_genome=rules.busco_genome.output,
        omark=[f"{OUT}/08_omark/{a}/{a}.sum" for a in ANNOTATIONS],
        toga2=[
            f"{setting_folder(setting)}/{name}"
            for setting in RUN_SETTINGS
            for name in ["query_genes.tsv", "query_annotation.bed"]
        ],
    output:
        f"{TABLES}/08_annotation_qc.tsv",
    params:
        toga2=" ".join(f"--toga2 {setting}={setting_folder(setting)}" for setting in RUN_SETTINGS),
    shell:
        "python scripts/08_qc_summary.py --dataset {DATASET} --annotations {ANNOTATIONS}"
        " --work-folder {OUT} --busco-lineage {BUSCO_LINEAGE} --query {QUERY}"
        " {params.toga2} --out {output}"
