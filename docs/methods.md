# Methods

<!--
Maintainer notes (not part of the methods text):
- Goal: with this file alone, another person can reconstruct the workflow. Keep it in step with config/params.yaml,
  the workflow rules and the decisions in HANDOFF.md; change it in the same commit as the code.
- Labels: [default] = the tool's default value or recommended procedure; [custom] = deliberately changed from the
  default (reason given); [project] = processing written for this project (no tool default exists).
- Software versions and TOGA2 settings were read from the containers and from TOGA2's saved run arguments
  (logs/project_args_*.yaml of the 2026-12-09 mock run). [TO FILL] = known only after the full run on the server.
- Citations checked on PubMed (2026-12-11), except those marked "not on PubMed" in the reference list.
-->

## Overview

Protein-coding genes of the Cuban crocodile (*Crocodylus rhombifer*) genome assembly were annotated with TOGA2
v2.0.12 (Malovichko et al. 2026), the successor of TOGA (Kirilenko et al. 2023). TOGA2 projects reference
transcripts onto a query genome through whole-genome alignment chains. Three annotations were produced:

- **S1:** TOGA2 with the Siamese crocodile (*C. siamensis*) telomere-to-telomere assembly as reference, a close
  relative of the query (same genus).
- **S2:** TOGA2 with the American alligator (*Alligator mississippiensis*) as reference, a distant relative
  (different family).
- **S3:** the S1 and S2 runs combined with `toga2.py integrate`.

All three annotations were assessed with BUSCO and OMArk and compared with seven NCBI RefSeq crocodilian
annotations processed in the same way.

All steps run as one Snakemake workflow (Mölder et al. 2021), and every bioinformatics tool runs in a pinned
Apptainer container (Kurtzer et al. 2017). Every parameter is read from one configuration file
(`config/params.yaml`). Step numbers below match the workflow rule files (`workflows/rules/NN_*.smk`).

| Step | What | Main tool |
|---|---|---|
| 01 | Assembly statistics and soft-masking check | own Python script |
| 04 | Genome conversion; reference annotation preparation | faToTwoBit; `toga2.py prepare-input` |
| 05 | Whole-genome alignment chains, each reference vs the query | make_lastz_chains v3.1.7 |
| 06 | Splice-site predictions in the query; one TOGA2 run per reference | `toga2.py spliceai`; `toga2.py run` |
| 07 | Integration of the two runs (S3) | `toga2.py integrate` |
| 08 | Annotation quality: proteomes, BUSCO, OMArk, TOGA2 classes, gene structure | BUSCO 6.1.0; OMArk 0.5.0 |
| 09 | Summary table and figures | Jupyter notebook |
| 10 | Final files with the query's NCBI sequence names | own Python script; UCSC BigBed tools |

Steps 02 (contamination screen with FCS-GX 0.5.5) and 03 (repeat masking with RepeatModeler 2.0.9 `-LTRStruct` and
RepeatMasker 4.2.6 `-xsmall`) are optional workflow steps, not in the default run, and were not run in this project;
see "Query assembly: quality, contamination and masking".

## Data

| Role | Species | Assembly | Annotation |
|---|---|---|---|
| Query | *C. rhombifer* | GCA_038503035.1 (ASM3850303v1; 10x Genomics linked reads, Supernova; 39,474 scaffolds) | none (annotated here) |
| Reference (S1, S3) | *C. siamensis* | GCF_062067050.1 (Csi_T2T_1.0; T2T) | RefSeq GCF_062067050.1-RS_2026_11 |
| Reference (S2, S3) | *A. mississippiensis* | GCF_030867095.1 (rAllMis1; chromosome level) | RefSeq GCF_030867095.1-RS_2023_09 |
| Comparison | *C. siamensis* | GCF_062067050.1 (as above) | RefSeq GCF_062067050.1-RS_2026_11 |
| Comparison | *A. mississippiensis* | GCF_030867095.1 (as above) | RefSeq GCF_030867095.1-RS_2023_09 |
| Comparison | *C. siamensis* | GCF_052110815.1 (ASM5211081v1) | RefSeq GCF_052110815.1-RS_2026_11 |
| Comparison | *A. sinensis* | GCF_000455745.1 (ASM45574v1) | NCBI *A. sinensis* Annotation Release 102 |
| Comparison | *C. porosus* | GCF_001723895.1 (CroPor_comp1) | NCBI *C. porosus* Annotation Release 100 |
| Comparison | *Gavialis gangeticus* | GCF_001723915.1 (GavGan_comp1) | NCBI *G. gangeticus* Annotation Release 100 |
| Comparison | *A. mississippiensis* | GCF_000281125.3 (ASM28112v4) | NCBI *A. mississippiensis* Annotation Release 102 |

Genomes (FASTA), annotations (GFF3) and proteins (FASTA) were downloaded from the NCBI FTP site on 2026-12-08. Each
file was checked against NCBI's published md5 checksum. Checksums of all inputs are listed in `data/README.md`.

Databases:

- BUSCO lineage `sauropsida_odb10` (release 2024-01-08). This is the lineage NCBI uses for crocodilian
  annotations, chosen so the values can be compared with theirs.
- OMAmer database `LUCA.h5`, OMA release of May 2026 (Zenodo record 20814376, md5
  87a322a0a6381a8de0b539d62e277054). LUCA is OMArk's default database.
- NCBI taxonomy (`taxdump.tar.gz`) for OMArk, downloaded by the workflow; md5 and date are recorded in the run log.
  [TO FILL: download date of the full run]

## Query assembly: quality, contamination and masking

**Assembly statistics (step 01, [project]).** The following were computed for the query and both references:

- sequence and contig counts, N50, GC content and N content. Contigs are the pieces between runs of N of any length.
- the share of non-N bases in lower case (soft-masked), overall and per sequence.

**Contamination.** No contamination screen was run in this project. The query assembly had already been screened
by NCBI with FCS-GX (Astashyn et al. 2024) before release:

- run 2023-08-30, database version 2023-01-24;
- no sequence was flagged;
- report: `GCA_038503035.1_ASM3850303v1_fcs_report.txt` on the NCBI FTP site.

**Repeat masking ([custom]: no re-masking).** All three genomes were used with the soft-masking they were deposited
with (query 30.6%, *C. siamensis* 34.9%, *A. mississippiensis* 31.6% of non-N bases in lower case). The
masking method of the query assembly is not documented. The soft-masking is carried into the 2bit files and
used by the aligner (step 05).

## Reference preparation (step 04)

**Sequence names ([project]).** NCBI sequence names contain a dot (e.g. `NC_143726.1`), which earlier versions of
the chain pipeline could not handle. All three genomes and both reference annotations therefore received copies
with every '.' replaced by '_':

- the 2bit files were written with faToTwoBit (UCSC 482), keeping the soft-masking;
- a table of original and new names was saved;
- the workflow stops if two names would become identical;
- the final annotation files are translated back to the NCBI names in step 10.

**TOGA2 reference input.** Each RefSeq GFF3 annotation was converted with `toga2.py prepare-input`
(`-f gff`). Gene-to-transcript mapping is taken from the GFF3. All RefSeq protein-coding transcripts were given
as input ([project]: no prior selection of isoforms). prepare-input then applied its own filters, all at defaults
except the isoform length threshold:

- Transcripts that are non-coding or frameshifted, that have internal coding exons shorter than 3 bp, or that have
  coding introns shorter than 30 bp are removed [default]. Names with illegal characters are corrected [default].
  The NMD filter is off (level 0) [default]. Fused gene models are marked, not removed, and fractured models
  are split into independent genes [default].
- **Isoform length filter [custom]:** an isoform is kept if its CDS (sum of coding exon lengths) is at least
  0.5 × the CDS of the longest isoform of its gene (`--relative_length_threshold 0.5`; default 0.8).
  - Reason: to keep more alternative isoforms while still excluding very short fragments. A threshold of 0 was
    rejected for that reason.
  - Effect on the full reference GFF3 files, counted before prepare-input's other filters:
    - *C. siamensis* (48,128 isoforms of 20,664 genes): 297 isoforms removed at 0.5 (2,313 at 0.8).
    - *A. mississippiensis* (48,040 isoforms of 20,269 genes): 476 removed at 0.5 (2,656 at 0.8).
- **U12 introns [default procedure]:** introns were classified as U2 or U12 type with intronIC 3.0.0, using
  prepare-input's defaults (minimum intron length 30 bp).
- **CESAR2 splice-site profiles:**
  - Reference-specific profiles were built by prepare-input from each reference annotation, using introns of at
    least 70 bp [default procedure of prepare-input]. TOGA2 otherwise uses profiles trained on human, mammals
    and birds; no crocodilian profiles are provided.
  - **Exception [custom]:** for non-canonical U12 acceptor sites, the equiprobable profile written by
    prepare-input was used instead of the one it computes (`toga2.py run --cesar_non_canon_u12_acceptor`).
  - Reason: the TOGA2 developers have used this equiprobable profile for their own references since v2.0.8
    (`test_input/hg38/TOGA2/currentAnnotation/CESAR2.0_profiles/README.md` in the TOGA2 repository). The file is
    identical to the developers' (md5 dcec5bb13d875ab4aa97a9d423f3d4ae). The first and last coding-exon profiles
    are TOGA2's own [default].

## Genome alignment chains (step 05)

Alignment chains between each reference (target) and the query were computed with make_lastz_chains v3.1.7
(Hiller lab; Nextflow pipeline, Di Tommaso et al. 2017). The pipeline runs LASTZ 1.04.52 alignment, chaining with
the UCSC kent tools (Kent et al. 2003), gap filling with a more sensitive LASTZ search, and chain cleaning. All
values are the pipeline's defaults [default], except that chain cleaning was switched off (see below). They are passed explicitly because v3.1.7 keeps them only in an
example parameter file:

| Group | Parameters |
|---|---|
| Chunking | target chunks 175 Mb with no overlap; query chunks 50 Mb with 10 kb overlap |
| LASTZ | K = 2400, L = 3000, H = 2000, Y = 9400, default scoring matrix |
| Chaining | `chain_linear_gap loose`; minimum chain score 1000 |
| Chain filling | on; LASTZ K = 2000, L = 3000; filled chains inserted at score ≥ 5000; gaps 30–20,000 bp in both genomes |
| Chain cleaning | off [custom] (pipeline default: on) |

**Chain cleaning off [custom].** chainCleaner (Suarez et al. 2017; the pipeline's `chainc`) removes alignments that
break chains, e.g. to paralogs or pseudogenes. On these data it ran out of memory in a 220 GB job (input: gap-filled
chains, 19 GB compressed), so it was skipped (`skip_clean_chain`). The gap-filled chains were then filtered at a
minimum chain score of 1000 with the pipeline's own final command (`chaintools filter`, also in the make_lastz_chains
image), which it skips together with cleaning. The filtered chains were used as TOGA2 input. Cleaning was
skipped for both references, so S1 and S2 had the same chain processing.

The alligator run was continued after a change of server from its merged chains before gap filling (the
pipeline's `fill_chains` checkpoint), with the same parameters; on the mock data this gives identical gap-filled
chains.

Compute settings only [custom]: the pipeline ran with Nextflow's local executor inside one job per reference, and
the memory and time requested per task were changed so that the tasks fill the node: LASTZ 1.6 GB and 10 h
(pipeline: 24 GB, 30 min; measured peak 1.2 GB), gap filling 1.6 GB and 6 h (24 GB, 30 min; measured peak
1.1 GB), chain scoring 8 GB
(50 GB), and 10 h for the chaining steps (2 h). Memory doubled on each retry as in the pipeline. These settings do
not change the alignments.

## Splice-site predictions (step 06)

SpliceAI (Jaganathan et al. 2019; spliceai 1.3.1, TensorFlow 2.20.0) was run on the whole query assembly with
`toga2.py spliceai`, which writes donor and acceptor probability tracks per strand as bigWig files. All prediction
settings were TOGA2 defaults [default]:

- 6 Mb chunks with 50 kb flanks;
- contigs ≥ 500 bp;
- probabilities ≥ 0.001 kept, rounded to 4 decimals.

Only the compute settings were changed: 500 parallel jobs (the default), 4 GB memory per job (default 24 GB) and
2 TensorFlow threads per job. These affect run time, not the predictions.

**Checks [project].** TOGA2 does not report it when it cannot read the SpliceAI tracks; it then annotates without
them. Two checks were therefore added:

- Before the TOGA2 runs, the tracks of the five longest query sequences were read with TOGA2's own command
  (`bigWigToWig -bed`). On the full data the workflow stops if this fails.
- After each run, the splice sites in TOGA2's exon table were counted by SpliceAI probability, to confirm that
  SpliceAI was used.

The TOGA2 container keeps TOGA2's own bigWigToWig (UCSC v489). The UCSC 482 version from bioconda lacks the `-bed`
option, so with it TOGA2 would run without SpliceAI.

## TOGA2 projection (step 06)

`toga2.py run` (TOGA2 v2.0.12) was run once per reference with the following inputs:

- the reference and query 2bit files and the step 05 chains;
- the reference transcripts, the isoform table, the U12 intron list and the CESAR2 profiles from step 04;
- the SpliceAI tracks.

All annotation parameters were TOGA2 defaults [default]. The values in effect, from TOGA2's saved run arguments:

| Stage | Setting (default value) |
|---|---|
| Chain filtering | min. chain score 15,000; min. score for orthologous chains 15,000 |
| Orthology classification | TOGA2's single- and multi-exon XGBoost models; probability threshold 0.5; long-distance model not used |
| Projection | fragmented projections assembled across query scaffolds (on); at most 100 chains per transcript; query search space ≤ 1 Mb; spanning chains used only to tell lost from missing; processed pseudogenes reported in a separate track |
| Exon alignment (CESAR2; Sharma et al. 2017) | memory bins 3, 5, 7, 10, 15 GB; projections needing > 15 GB are not aligned; assembly gaps = ≥ 10 Ns; exon locus flank 100 bp |
| SpliceAI use | correction mode 3 (canonical U2 sites corrected when an alternative site has higher SpliceAI support; the developers' recommendation for vertebrates); min. splice-site probability 0.02; probability margin 0.02; query-specific intron gain search off |
| Mutation and loss classification | BLOSUM62; search for a stop codon beyond the alignment end (on); classes FI, I, PI, UL, L, M, PG, PP |
| Orthology resolution | projections of classes FI, I, PI, UL considered; many:many groups of ≤ 50 sequences resolved with gene trees (PRANK v.250331, commit 8f129f5, Löytynoja 2014; IQ-TREE 2.4.0, Minh et al. 2020; 1 CPU per tree) |
| UTRs | projected from the reference; a projected UTR exon may exceed the reference one by up to 3,000 bp or 2.5×; unaligned UTR ends extrapolated (on) |

**Execution ([project]; does not change results).**

- TOGA2's parallel steps ran with Nextflow's local executor inside the container: one compute node per TOGA2
  run, 256 CPUs and 700 GB. S1 ran up to its alignment step on a node of a previous server with 128 CPUs and
  220 GB, and was finished on the second server (below).
- TOGA2 aligns each CESAR2 memory class (3, 5, 7, 10, 15 GB per job) with its own Nextflow, all at the same time.
  Each class was given its share of the job's memory (3 GB: 340, 5 GB: 115, 7 GB: 112, 10 GB: 50, 15 GB: 45 GB in
  total), so that all classes together fit the node.
- S1: the first run stopped after 40 of its 540 alignment batches (all
  5 GB and 7 GB jobs) were killed for lack of memory. Only these 40 batches were rerun, with TOGA2's own resume
  (`--resume_from alignment --selected_alignment_batches`) and the same TOGA2 image; the 500 finished batches and
  all earlier steps were kept, and the run continued from there with the same inputs. The resume ran as a smaller
  job (40 CPUs, 250 GB; each batch runs on one CPU), on the second server. TOGA2's preprocessing files store
  the project's path, so the containers there saw the project folder also at its path on the previous server.
- Temporary files were written inside the run folder (`--local_tmp`).
- The CESAR2 source was patched in one place: the buffer for the profile path was enlarged from 256 to 1,024 bytes,
  with bounded writes. Long paths otherwise overflowed it (crashes seen in 2 of 150 jobs during testing). The
  alignment algorithm is unchanged.

**UTRs of genes split across scaffolds ([custom], step 11).** TOGA2 2.0.12 writes a gene that lies on several query
scaffolds as pieces (`transcript#gene#chains$1`, `$2`, ...), and its UTR step (`utr_projector`) wrote these pieces
without UTRs: it could not read their chain field. A patch (`workflows/containers/toga2_utr_fragments.patch`) assigns
each terminal piece to its chain through TOGA2's exon table and gives the 5'UTR to the piece with the first exon and
the 3'UTR to the piece with the last one. It also fixes the choice of terminal exon for unprojected adjacent UTRs on
the minus strand, which the pieces need. Coding sequences are unchanged. S1 ran with the unpatched image; the patch was
applied afterwards to its final files (TOGA2 had removed the intermediate files needed to resume it). TOGA2's own UTR
step (patched) and GTF conversion (bed2gtf) were rerun with the run's recorded settings, after checking that the
unpatched programs, run the same way, reproduce TOGA2's files exactly. Only the pieces of split genes were changed
[project]: every other projection keeps TOGA2's original line, including those whose minus-strand adjacent UTR the
patched program would also have changed. The UCSC browser tracks of S1 keep the unpatched UTRs.
[TO FILL: number of split-gene pieces and pieces gaining a UTR in S1; how S2 is run]

## Integration of the two runs: setting S3 (step 07)

The *C. siamensis* (S1) and *A. mississippiensis* (S2) runs were combined with `toga2.py integrate` (TOGA2 v2.0.12).
Inputs per run:

- the annotation with projected UTRs (`query_annotation.with_utrs.bed`), the exon metadata, the protein and
  nucleotide sequences, the reference isoform table, and both UCSC BigBed files (annotation and decorator).

Settings:

- **Annotation with UTRs [custom input choice]:** TOGA2 accepts either the CDS-only or the UTR-containing
  annotation here, and the developers' example uses the CDS-only file. The UTR file was used so that S3 keeps
  UTRs like S1 and S2. integrate selects projections by their CDS and copies the chosen BED lines unchanged, so the
  choice of projections and proteins is the same.
- **Tie priority [set explicitly]:** *C. siamensis* first, then *A. mississippiensis*. Without priorities TOGA2
  uses the order of the runs in the input file.
- **Preferred classes [default]:** FI, I, PI, UL (`-l`) when building query genes.
- **Novelty thresholds [default]:** paralogous and lost projections are kept only if enough of their exon
  sequence does not overlap an (intact) ortholog. Thresholds: 0.3 of exon length and 15 bp.
- The query sequence sizes were provided so that integrate writes the combined UCSC browser files.

## Final annotation files with NCBI sequence names (step 10, [project])

For S1, S2 and S3, the following TOGA2 files were translated from the tool-safe query names back to the NCBI sequence
names using the step 04 name table:

- the annotation BED files (with and without UTRs), the gene BED, the GTF, the processed-pseudogene track and the
  table of inactivating mutations;
- the UCSC browser files (annotation and mutation-decorator BigBed). These were converted to text, translated,
  and rebuilt with bedToBigBed using TOGA2's own schema files and the query sequence sizes. Their search
  index (`.ix`/`.ixx`) contains no sequence names and was copied.

Each translated file was translated back and checked to be identical to TOGA2's original. Protein and nucleotide
FASTA files and gene tables contain no sequence names and were used as written by TOGA2.

## Annotation quality assessment (step 08)

All annotations were assessed in the same way: S1, S2, S3 and the seven RefSeq annotations. The same software,
versions and databases were used for all of them; values reported by NCBI were not used.

**One protein per gene [project].** BUSCO and OMArk were given one protein per gene: the longest. Ties went to the
protein ID that sorts first.

- **RefSeq:** each protein was assigned to its gene through the CDS features in the GFF3. Proteins without a CDS
  feature were left out (number recorded in the step report).
- **TOGA2 (S1, S2, S3):**
  - Proteins from `protein.fa.gz` were assigned to query genes with TOGA2's `query_genes.tsv`.
  - Alignment gap characters and a terminal stop were removed; internal stop codons were kept and counted.
  - Genes split over several scaffolds were used as TOGA2's single combined protein.
- **TOGA2 classes in the proteomes [custom]:** only projections classified fully intact (FI), intact (I),
  partially intact (PI) or uncertain loss (UL) were kept; the same classes integrate prefers. Lost (L) and
  missing (M) projections can contain premature stop codons or assembly gaps, while RefSeq protein files contain
  no such models. Keeping them would therefore not compare like with like.

**BUSCO** 6.1.0 (Tegenfeldt et al. 2025; HMMER 3.4), lineage `sauropsida_odb10`:

- Protein mode was run on every proteome [default parameters].
- Genome mode was run on the query assembly as an upper bound for annotation completeness [default parameters;
  gene predictor miniprot 0.18-r281, BUSCO 6's default for eukaryotic genomes].
- Runs were offline with the downloaded lineage, and BUSCO's usage reporting was switched off
  (`--opt-out-run-stats`); neither affects the results.

**OMArk** 0.5.0 (Nevers et al. 2025) with OMAmer 2.1.2 (Rossier et al. 2021) and the `LUCA.h5` database, default
parameters [default]. Proteins were placed with `omamer search`, and OMArk then reported:

- completeness against the conserved hierarchical orthologous groups of the ancestral clade it selects from the
  placements;
- consistency of the whole proteome (consistent, inconsistent, likely contamination, unknown).

**TOGA2 gene classes [project].** For S1, S2 and S3, each query gene was given the class of its best projection
(order FI > I > PI > UL > L > M > PG > PP). The class was read from TOGA2's BED colour code. All three are
counted the same way because integrate (S3) writes no per-reference-gene loss table.

**Gene structure [project].** For the protein kept per gene, the following were computed:

- protein length;
- CDS length and number of coding exons (TOGA2: the coding part of the BED12 blocks; RefSeq: the CDS features of
  the GFF3);
- the share of single-coding-exon genes and the number of proteins with internal stop codons.

**Summary (notebook 09, [project]).** The following were tabulated and plotted for all annotations (descriptive
only, no statistical tests: one annotation per genome):

- BUSCO (complete single/duplicated, fragmented, missing) and OMArk completeness and consistency;
- TOGA2 gene classes for S1, S2 and S3;
- the distributions of protein length and coding exon number;
- for S3, the number of genes supported by each reference run or by both (from integrate's
  `query_genes_by_reference.tsv`).

S1 and S2 differ in evolutionary distance to the query, but also in the quality of the reference (T2T vs
chromosome-level assembly; RefSeq annotation of 2026 vs 2023). Their comparison therefore shows the combined effect
of the choice of reference, not the effect of distance alone.

## Software and reproducibility

- **Workflow:** Snakemake 9.24.0, Python 3.12 (pandas, numpy, matplotlib, seaborn), Nextflow 25.10.4 for
  make_lastz_chains. Environment file: `environment.yml` [TO FILL: lock file of the server run].
- **Containers:** Apptainer 1.6.0. Images are pinned by sha256 digest in `config/containers.yaml`:
  - make_lastz_chains 3.1.7 (Hiller lab image);
  - BUSCO 6.1.0 and OMArk 0.5.0 (BioContainers).
- **TOGA2 image:** built in this project from `workflows/containers/toga2.def`, because the developers' image
  stops at v2.0.10. Contents:
  - TOGA2 v2.0.12 (git tag) with the CESAR2 patch above;
  - Nextflow 26.10.7;
  - intronIC 3.0.0, spliceai 1.3.1 with TensorFlow 2.20.0, PRANK commit 8f129f5, IQ-TREE 2.4.0
    (sha256-checked);
  - UCSC tools 482 and TOGA2's own bigWigToWig v489.
- **Configuration:** every parameter is in `config/params.yaml`. Every step writes a full log and a short report
  with input and output checksums (`logs/`).
- **Testing:** before the full run, the workflow was run end to end on a small test set made from the real data:
  - a 10 Mb *C. siamensis* region with the median protein-coding gene density (58 genes);
  - the 42 query scaffolds (10.1 Mb) matching that region: the region was aligned to the query assembly with
    minimap2 `asm10`, and scaffolds with ≥ 50% of their length aligned at MAPQ ≥ 20 were kept;
  - the *A. mississippiensis* region holding the same genes;
  - 500 random genes of each comparison annotation (seed 42).

  Test results only confirmed that the code runs and were not interpreted.
- **Compute:** [TO FILL: server, node type, run times of the full run].

## Deviations from tool defaults (summary)

| Step | Tool | Setting | Used | Default | Reason |
|---|---|---|---|---|---|
| 01–05 | — | Repeat masking | existing soft-masking kept | (re-mask) | assemblies deposited soft-masked |
| 02 | — | Contamination screen | NCBI's FCS-GX report used | (own screen) | NCBI screen clean; no own run |
| 04 | all | Sequence names | '.' → '_' (reverted in step 10) | — | tool compatibility; no effect on content |
| 04 | prepare-input | `--relative_length_threshold` | 0.5 | 0.8 | keep more alternative isoforms, still exclude short fragments |
| 06 | TOGA2 run | non-canonical U12 acceptor profile | equiprobable | prepare-input's computed profile | follows the TOGA2 developers' practice since v2.0.8 |
| 05 | make_lastz_chains | chain cleaning (`skip_clean_chain`) | off; chains then filtered at score ≥ 1000 | on | chainCleaner ran out of memory (220 GB job; 19 GB compressed input) |
| 05 | make_lastz_chains | memory / time per task | LASTZ 1.6 GB, 10 h; gap filling 1.6 GB, 6 h; chain scoring 8 GB; chaining steps 10 h | 24 GB, 30 min; 24 GB, 30 min; 50 GB; 2 h | compute only (measured LASTZ peak 1.2 GB; long tasks were killed at 30 min) |
| 06 | TOGA2 spliceai | memory per job | 4 GB | 24 GB | compute only (measured ~3.4 GB per job; sets how many jobs run at once) |
| 06 | TOGA2 image | CESAR2 profile-path buffer | 1,024 bytes | 256 bytes | bug fix; algorithm unchanged |
| 06/11 | TOGA2 UTR step | UTRs of split-gene pieces | projected (patch) | none written | bug fix; coding sequences unchanged; only split-gene pieces changed; S1: applied to the final files, browser tracks unpatched |
| 07 | integrate | input BED | with UTRs | either allowed | S3 keeps UTRs like S1 and S2 |
| 07 | integrate | run priority | *C. siamensis* first | input order | stated explicitly |
| 08 | — | proteome per annotation | longest protein per gene; TOGA2: FI, I, PI, UL only | — | same rule for all annotations; comparable with RefSeq |
| 08 | — | TOGA2 classes | per query gene, best projection | (per reference transcript) | same for S1, S2 and S3 |

All other parameters of TOGA2, make_lastz_chains, SpliceAI, BUSCO and OMArk were left at their defaults.

## References

- Astashyn A, et al. (2024) Rapid and sensitive detection of genome contamination at scale with FCS-GX. *Genome
  Biol* 25:60. doi:10.1186/s13059-024-03198-7
- Di Tommaso P, et al. (2017) Nextflow enables reproducible computational workflows. *Nat Biotechnol* 35:316–319.
  doi:10.1038/nbt.3820
- Jaganathan K, et al. (2019) Predicting splicing from primary sequence with deep learning. *Cell* 176:535–548.
  doi:10.1016/j.cell.2018.12.015
- Kent WJ, et al. (2003) Evolution's cauldron: duplication, deletion, and rearrangement in the mouse and human
  genomes. *Proc Natl Acad Sci USA* 100:11484–11489. doi:10.1073/pnas.1932072100
- Kirilenko BM, et al. (2023) Integrating gene annotation with orthology inference at scale. *Science*
  380:eabn3107. doi:10.1126/science.abn3107
- Kurtzer GM, et al. (2017) Singularity: scientific containers for mobility of compute. *PLoS One* 12:e0177459.
  doi:10.1371/journal.pone.0177459
- Löytynoja A (2014) Phylogeny-aware alignment with PRANK. *Methods Mol Biol* 1079:155–170.
  doi:10.1007/978-1-62703-646-7_10
- Malovichko et al. (2026) TOGA2. *bioRxiv*. doi:10.64898/2026.06.30.735536 (not on PubMed; check authors and
  title)
- Minh BQ, et al. (2020) IQ-TREE 2: new models and efficient methods for phylogenetic inference in the genomic era.
  *Mol Biol Evol* 37:1530–1534. doi:10.1093/molbev/msaa015
- Mölder F, et al. (2021) Sustainable data analysis with Snakemake. *F1000Research*.
  doi:10.12688/f1000research.29032.3
- Nevers Y, et al. (2025) Quality assessment of gene repertoire annotations with OMArk. *Nat Biotechnol*
  43:124–133. doi:10.1038/s41587-024-02147-w
- Rossier V, et al. (2021) OMAmer: tree-driven and alignment-free protein assignment to subfamilies outperforms
  closest sequence approaches. *Bioinformatics* 37:2866–2873. doi:10.1093/bioinformatics/btab219
- Suarez HG, Langer BE, Ladde P, Hiller M (2017) chainCleaner improves genome alignment specificity and
  sensitivity. *Bioinformatics* 33:1596–1603. doi:10.1093/bioinformatics/btx024
- Sharma V, Schwede P, Hiller M (2017) CESAR 2.0 substantially improves speed and accuracy of comparative gene
  annotation. *Bioinformatics* 33:3985–3987. doi:10.1093/bioinformatics/btx527
- Tegenfeldt F, et al. (2025) OrthoDB and BUSCO update: annotation of orthologs with wider sampling of genomes.
  *Nucleic Acids Res* 53:D516–D522. doi:10.1093/nar/gkae987
- To add (not on PubMed; take the citation from each tool's documentation): intronIC, LASTZ (Harris 2007, PhD
  thesis), make_lastz_chains (citation requested in its README), miniprot (Li 2023, *Bioinformatics*, to check).
