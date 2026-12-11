# Project context

General, non-sensitive context: enough to understand and run the code.
Hypotheses, sample details and unpublished findings go in `project_context.private.md` (not in git).
Current state, decisions and open questions are in `HANDOFF.md`.

## In one sentence

Annotate protein-coding genes in the public Cuban crocodile (*Crocodylus rhombifer*) genome assembly with TOGA2,
with the Siamese crocodile T2T assembly as reference (S1), the American alligator (S2), and both integrated (S3),
and compare the quality of the three annotations with each other and with existing crocodilian RefSeq annotations.

## Data overview

| Data type | Species | Source | Notes |
|---|---|---|---|
| Query genome assembly | *C. rhombifer* | GCA_038503035.1 (ASM3850303v1) | 10x linked reads, Supernova; 39,474 scaffolds, scaffold N50 478 kb, contig N50 99 kb; already contains lowercase (masking origin unknown) |
| Reference 1: genome + annotation | *C. siamensis* | GCF_062067050.1 (Csi_T2T_1.0), RefSeq annotation GCF_062067050.1-RS_2026_11 | T2T, 15 chromosomes, 20,664 protein-coding genes |
| Reference 2: genome + annotation | *A. mississippiensis* | GCF_030867095.1 (rAllMis1), RefSeq annotation GCF_030867095.1-RS_2023_09 | Chromosome-level VGP assembly, 20,269 protein-coding genes |
| Comparison proteomes | 6 crocodilian species/assemblies | 7 NCBI RefSeq annotations (see `metadata/genomes.tsv`) | Only used for the quality summary table |

- Full dataset registry: `data/README.md`
- Genome sheet (roles of all genomes): `metadata/genomes.tsv`
- Reference files on each machine: variables listed in `config/refs.example.env`
- Local test subset (mock data, step 00): matched regions, so TOGA2 finds real orthologs. A ~10 Mb *C. siamensis*
  region; the *C. rhombifer* scaffolds that align to it (minimap2); the *A. mississippiensis* region holding the
  same genes (shared RefSeq gene symbols); annotations and comparison proteomes subset to match

## Where things run

- **Local (Mac, Lima VM 'apptainer'):** write code on the Mac; run the workflow on the mock data inside the Linux VM
  (arm64 Ubuntu with Apptainer; the amd64 images run through Rosetta). FCS-GX (optional mode `with_fcs`) can run
  only on a server node with 512 GiB RAM.
  Budget: 10 threads, 24 GB RAM.
- **Server (SLURM, Apptainer):** the user pulls the code from git and runs it, first on the mock data,
  then on the full data. Server runs container images only as sandbox folders. No AI agent runs on the server.
- **Software:** one conda environment `croc_toga2` (`environment.yml`: Snakemake, Nextflow, Python libraries);
  every tool of steps 02–08 runs in an Apptainer container (`config/containers.yaml`, pinned by digest; TOGA2 image
  built from `workflows/containers/toga2.def`), fetched and tested by `scripts/fetch_containers.sh`
  (see `RULES.md` section 16).
- **Resources:** local runtime estimates (from–to per step) and recommended server CPUs/RAM per tool are in
  `docs/resources.md`; update the estimates with measured times after each local mock run.

## Conventions

- Genome IDs: `<species code>_<assembly name>`, e.g. `crhom_ASM3850303v1`, `csia_Csi_T2T_1.0` (see `metadata/genomes.tsv`)
- Species codes: `crhom` = *C. rhombifer*, `csia` = *C. siamensis*, `cpor` = *C. porosus*,
  `amis` = *A. mississippiensis*, `asin` = *A. sinensis*, `ggan` = *G. gangeticus*
- Annotation settings (all three analysed and reported; owner 2026-12-11): `S1` = TOGA2 with *C. siamensis*;
  `S2` = TOGA2 with *A. mississippiensis*; `S3` = S1 and S2 combined with `toga2.py integrate`.
- Reference annotation BED names: TOGA2 convention `transcript_id#gene_id`
- Proteomes for BUSCO/OMArk: one protein per gene (longest isoform), for every annotation in the same way

## Analysis plan

0. Build the mock dataset (query scaffolds + reference chromosome subsets).
1. Assembly QC of the query: contiguity statistics and masking check (% lowercase overall and per scaffold).
2. Optional (mode `with_fcs`, not in the default run): contamination screen with FCS-GX, report only. By default the
   user checks the assembly's contamination report beforehand; for this query NCBI's own FCS-GX report is clean.
3. Optional (mode `with_repeat_masking`, not in the default run): repeat masking with RepeatModeler + RepeatMasker
   (soft); the later steps then use the new masking. Decided beforehand from the step 01 masking check; for this
   project the existing soft-masking is kept.
4. Reference preparation: download both references, `toga2.py prepare-input` (BED12, isoform file, U12 file), 2bit files.
5. Whole-genome alignment chains query vs each reference with `make_lastz_chains` v3.1.7 (Nextflow pipeline, container).
6. TOGA2 runs: *C. siamensis* (= setting S1) and *A. mississippiensis* (= setting S2).
7. TOGA2 integration of both runs = setting S3.
8. Annotation QC: BUSCO protein mode (`sauropsida_odb10`), OMArk, TOGA2 loss classes, gene structure statistics;
   assembly BUSCO (genome mode) of the query as an upper bound. The same BUSCO/OMArk versions are rerun on the
   7 RefSeq crocodilian proteomes.
9. Summary table and figures (notebook).

Figures of notebook 09 (list confirmed by the owner 2026-12-11; all proteomes computed the same way, with the same
BUSCO/OMArk versions and databases):

- BUSCO C/S/D/F/M: S1, S2, S3, the query assembly (genome mode) and the 7 RefSeq annotations
- OMArk completeness and consistency for the same proteomes
- TOGA2 gene classes for S1, S2 and S3
- Gene structure: length of the longest protein and its coding exons per gene
- S3 by reference: which reference run(s) support each S3 gene (what each reference adds to the other)

Dropped (owner 2026-12-11): NCBI-reported BUSCO values (other BUSCO versions), contig N50 vs BUSCO (needs the
comparison assemblies), step 02/03 summaries (optional modes, not in the default run).

## Known limitations of the approach

- TOGA2 authors report that even so it annotates UTRs from the reference, RNA-seq based UTR annotation is always preferable.
- The query is fragmented (contig N50 99 kb): many genes span scaffold breaks, which lowers completeness regardless
  of the annotation method. TOGA2 joins a gene's pieces from several scaffolds into one projection (seen on the
  mock data: one gene from 3 scaffolds, BED pieces `$1`–`$3`, one stitched protein).
- BUSCO values recomputed here may differ from values NCBI reports for the same RefSeq annotations (NCBI used BUSCO
  4.0.2–5.7.1); only the recomputed values are reported, so all proteomes are measured the same way.

## Terms and abbreviations

- **TOGA2**: Tool to infer Orthologs from Genome Alignments, v2 (Hiller lab; Malovichko et al., bioRxiv 2026,
  doi 10.64898/2026.06.30.735536)
- **Chains**: UCSC-format pairwise genome alignment chains, input for TOGA2
- **FCS-GX**: NCBI Foreign Contamination Screen, genome cross-species module
- **EGAP**: NCBI Eukaryotic Genome Annotation Pipeline (produces RefSeq annotations)
- **T2T**: telomere-to-telomere (gapless) assembly
- **OMArk**: proteome quality tool (completeness + consistency against OMA gene families)
