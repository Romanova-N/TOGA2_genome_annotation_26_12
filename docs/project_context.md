# Project context

General, non-sensitive context: enough to understand and run the code.
Hypotheses, sample details and unpublished findings go in `project_context.private.md` (not in git).
Current state, decisions and open questions are in `HANDOFF.md`.

## In one sentence

Annotate protein-coding genes in the public Cuban crocodile (*Crocodylus rhombifer*) genome assembly with TOGA2,
using one reference (Siamese crocodile T2T) or two integrated references (Siamese crocodile + American alligator),
and compare the quality of both annotations with each other and with existing crocodilian RefSeq annotations.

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

- **Local (macOS arm64, no containers):** write code and run the full workflow on the mock data with every tool
  that installs on macOS; FCS-GX (Linux-only) is tested on the server only. Budget: 10 threads, 24 GB RAM.
- **Server (Linux, SLURM, conda only, no containers):** the user pulls the code from git and runs it,
  first on the mock data, then on the full data. No AI agent runs on the server.
- **Conda environments:** all made from hand-written files in git, identically on the Mac and the server.
  Main project environment `croc_toga2` (`environment.yml`); named tool environments `croc_toga2_tool` and
  `croc_lastz_chains`, created with the tools themselves by `scripts/install_tools.sh`; per-step environments in
  `workflows/envs/` (BUSCO, OMArk, RepeatModeler/Masker, AGAT, FCS-GX) built by Snakemake. FCS-GX has no macOS
  build, so its environment is only ever built on the server. `mamba env export` output is platform-specific and
  is never used to create an environment on the other machine (see `RULES.md` section 16).
- **Resources:** local runtime estimates (from–to per step) and recommended server CPUs/RAM per tool are in
  `docs/resources.md`; update the estimates with measured times after each local mock run.

## Conventions

- Genome IDs: `<species code>_<assembly name>`, e.g. `crhom_ASM3850303v1`, `csia_Csi_T2T_1.0` (see `metadata/genomes.tsv`)
- Species codes: `crhom` = *C. rhombifer*, `csia` = *C. siamensis*, `cpor` = *C. porosus*,
  `amis` = *A. mississippiensis*, `asin` = *A. sinensis*, `ggan` = *G. gangeticus*
- Annotation settings (only these two are analysed and reported): `S1` = TOGA2 with *C. siamensis* only;
  `S2` = *C. siamensis* + *A. mississippiensis* combined with `toga2.py integrate`. `integrate` takes finished
  single-reference runs as input, so an *A. mississippiensis* run is made, but only as a technical intermediate of S2.
- Reference annotation BED names: TOGA2 convention `transcript_id#gene_id`
- Proteomes for BUSCO/OMArk: one protein per gene (longest isoform), for every annotation in the same way

## Analysis plan

0. Build the mock dataset (query scaffolds + reference chromosome subsets).
1. Assembly QC of the query: contiguity statistics and masking check (% lowercase overall and per scaffold).
2. Contamination screen with FCS-GX; report only, the user decides on removal before a cleaned assembly is written.
3. Repeat masking with RepeatModeler + RepeatMasker (soft), only if the step 01 report shows the masking is insufficient.
4. Reference preparation: download both references, `toga2.py prepare-input` (BED12, isoform file, U12 file), 2bit files.
5. Whole-genome alignment chains query vs each reference with `make_lastz_chains` v2.0.9 (no containers).
6. TOGA2 runs: *C. siamensis* (= setting S1) and *A. mississippiensis* (intermediate, input for S2 only).
7. TOGA2 integration of both runs = setting S2.
8. Annotation QC: BUSCO protein mode (`sauropsida_odb10`), OMArk, TOGA2 loss classes, gene structure statistics;
   assembly BUSCO (genome mode) of the query as an upper bound. The same BUSCO/OMArk versions are rerun on the
   7 RefSeq crocodilian proteomes.
9. Summary table and figures (notebook).

Planned figures (proposal, to confirm when step 09 is written):

- BUSCO C/S/D/F/M stacked bars: S1, S2, query assembly (genome mode) and the 7 RefSeq annotations
- OMArk completeness and consistency stacked bars for the same set
- TOGA2 loss classes (intact / lost / missing / ...) for S1 and S2
- Overlap of annotated genes between S1 and S2 (what adding the alligator reference contributes)
- Gene structure distributions (CDS length, exons per gene) for S1/S2 vs reference annotations
- Assembly contiguity (contig N50) vs BUSCO completeness for all genomes in the table
- Step 01–03 summaries: masking per scaffold, FCS-GX hits by taxon, repeat classes (if re-masked)

## Known limitations of the approach

- TOGA2 projects reference genes: only protein-coding CDS of genes present in the references; no UTRs, ncRNA or
  lineage-specific genes. Comparisons with RefSeq (EGAP) annotations are therefore not like-for-like.
- The query is fragmented (contig N50 99 kb): many genes span scaffold breaks, which lowers completeness regardless
  of the annotation method. TOGA2 joins a gene's pieces from several scaffolds into one projection (seen on the
  mock data: one gene from 3 scaffolds, BED pieces `$1`–`$3`, one stitched protein).
- BUSCO values recomputed here may differ from values NCBI reports (different BUSCO versions); both are kept.

## Terms and abbreviations

- **TOGA2**: Tool to infer Orthologs from Genome Alignments, v2 (Hiller lab; Malovichko et al., bioRxiv 2026,
  doi 10.64898/2026.06.30.735536)
- **Chains**: UCSC-format pairwise genome alignment chains, input for TOGA2
- **FCS-GX**: NCBI Foreign Contamination Screen, genome cross-species module
- **EGAP**: NCBI Eukaryotic Genome Annotation Pipeline (produces RefSeq annotations)
- **T2T**: telomere-to-telomere (gapless) assembly
- **OMArk**: proteome quality tool (completeness + consistency against OMA gene families)
