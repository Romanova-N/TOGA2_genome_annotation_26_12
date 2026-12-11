# Step 10: the final annotation files of S1 and S2 with the query's NCBI sequence names (e.g. JAVSML010024622.1),
# translated back from step 04's tool-safe names ('.' -> '_') with step 04's name table. Only TOGA2 files that contain
# query sequence names are translated (BED, GTF, pseudogenes, inactivating mutations, and the UCSC browser BigBed
# files: annotation + decorator with the inactivating mutations); protein/nucleotide FASTA and gene tables have none
# and stay in the TOGA2 folders. Runs in the toga2 container (UCSC BigBed tools and TOGA2's BigBed schemas).
# Output: data/processed/<dataset>/10_<setting>_ncbi_names/10_<setting>_<TOGA2 file name>


rule step10:
    input:
        [f"data/processed/{DATASET}/10_{setting}_ncbi_names" for setting in ["S1", "S2"]],


rule ncbi_names:
    input:
        names=f"{OUT}/04_{QUERY}_sequence_names.tsv",
        sizes=rules.query_sequence_sizes.output,
        # S1 = the C. siamensis TOGA2 run (step 06), S2 = the integrated annotation (step 07)
        bed=lambda wildcards: (
            f"{OUT}/06_{REFERENCES[0]}_toga2/query_annotation.bed"
            if wildcards.setting == "S1"
            else f"{OUT}/07_S2_integrated/query_annotation.bed"
        ),
    output:
        directory(f"data/processed/{DATASET}/10_{{setting}}_ncbi_names"),
    wildcard_constraints:
        setting="S1|S2",
    params:
        folder=lambda wildcards, input: str(Path(input.bed).parent),
    resources:
        # the BigBed text (HTML alignments included) is held in memory: mock 148 records ~ 0.4 MB compressed; the
        # full annotation has ~400x as many records (estimate, not measured)
        mem_mb=4000 if DATASET == "mock" else 32000,
        runtime=60 if DATASET == "mock" else 240,
    shell:
        "{TOGA2} python scripts/10_ncbi_names.py --dataset {DATASET} --setting {wildcards.setting}"
        " --names {input.names} --sizes {input.sizes} --toga2-folder {params.folder} --out-folder {output}"
