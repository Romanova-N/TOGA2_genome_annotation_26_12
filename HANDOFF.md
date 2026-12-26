# Project handoff

Current state of the project, so the next session (agent or person) can continue without reading old chats.
Keep it short and current: rewrite sections instead of appending. The dated history goes in `docs/notes.md`.
State facts that can be verified, and link the notebook, script or report that supports them.
This file is in git: no unpublished results in detail, no sample-level details, no private paths or credentials.
Sensitive details go in `docs/project_context.private.md`.

## Current state

Container rebuild (2026-12-09), in a new project folder (`TOGA2_genome_annotation_26_12_containers`), copied from
the conda project (last commit `68e22cd`) plus its uncommitted `docs/notes.md`. Copied data: `data/raw/` and
`data/interim/00_mock/` (mock inputs); no other outputs. Every tool of steps 02–08 runs in an Apptainer container
(`config/containers.yaml`); the workflow runs on Linux only (with Lima VM on Mac).
Mac VM ready (2026-12-09): restricted mounts, Miniforge + `croc_toga2`, all six images fetched/built and checked
by `scripts/fetch_containers.sh` (reports `logs/fetch_containers_2026-12-09_1705_report.md` and `..._1743_report.md`):
both tools' own test data pass (make_lastz_chains v3.1.7: 31 chains; TOGA2 2.0.12: 3 projections).
**Mock run in the VM done (2026-12-09, 19:58–21:01): steps 04–08 and 10, all 34 jobs OK** (SpliceAI tracks computed
before, 37 min). TOGA2 now really uses SpliceAI (~87% of splice sites with a probability; the old conda runs: 0%):
fixed by keeping TOGA2's own bigWigToWig v489 in the image and checked by two new step 06 checks. Step 10 writes the
final files with NCBI sequence names (`data/processed/mock/10_*`).
Since 2026-12-11 there are three settings: S1 = TOGA2 with C. siamensis, S2 = with the alligator, S3 = both integrated
(the integrated annotation was called S2 before; its old mock outputs and logs of steps 07, 08 and 10 were deleted
2026-12-11 and rebuilt by the mock rerun).
**Mock rerun in the VM done (2026-12-11, 17:41–17:58): 22 jobs OK** (steps 01, 04, 06–08, 10; chains and SpliceAI
reused); every dry run of the modes checked.
Legacy cleanup 2026-12-11 (owner's list): steps 02/03 became opt-in modes, `config/params.yaml` restructured
(sections per step, labels as in methods.md; `toga2.relative_length_threshold` -> `prepare_input.relative_length_threshold`;
`repeat_masking.genomes_mock/full` -> `genomes`; unused keys removed), `R/`, `metadata/samples.tsv` and one-off
helpers in `tools/` deleted, `Used in:` lines fixed.
QC values of the mock run: `results/tables/mock/08_annotation_qc.tsv` (test data, not for
interpretation). Details: `docs/notes.md` 2026-12-09 (evening).
The rewrite is uncommitted (owner reviews and commits).

## Next step

Owner: review the 2026-12-11 mock run (reports in `logs/mock/*2026-12-11_17*_report.md`, table
`results/tables/mock/08_annotation_qc.tsv`, `notebooks/09_summary.html`), run `pre-commit run --all-files` once more, review and commit.
Owner to note: UL projections in the TOGA2 proteomes can carry stop codons (mock: MARK1 alligator projection, class UL,
1 stop + 1 frameshift, in S2 and S3); follows from `proteome.toga2_classes` = FI,I,PI,UL (owner 2026-12-11).
Server (scratch copy of the project): mock run OK (2026-12-12, 15/15 jobs, ~14 min). Full run `full no_qc` started
2026-12-12: step 04 and SpliceAI done (SpliceAI ~9.5 h incl. queue), SpliceAI track check passed. The chain jobs
(7 days each) never started: the project's limit on CPUs x requested minutes of running jobs is 432,000, one whole
node counts 256 CPUs. Changed: chains in 12 h attempts in `main`, resubmitted by Snakemake (`chains.retries_full`).
Restarted 2026-12-13 10:16; stopped 2026-12-16: with the pipeline's task requests only 9 LASTZ tasks ran at once and
the long ones were killed at 30 min without ever being retried (`docs/notes.md` 2026-12-16). Fixed by
`chains.task_resources` (`ebcbc39`). Scratch backed up as tar files to project storage before the server migration.
SpliceAI memory per job 12 -> 4 GB (2026-12-16), so SpliceAI and everything after it rerun (owner: rerun all).
Restarted after the migration: SpliceAI done, chains running, with the unpatched TOGA2 image. 2026-12-23: alligator
in gap filling (330 of 1,000 tasks), both chain jobs waiting in the queue; gap filling sped up (decision table).
2026-12-24: C. siamensis chains stuck at the last step, chain cleaning (chainc): out of memory in the 220 GB job
(input 19 GB compressed; `docs/notes.md` 2026-12-24); alligator at ~714 of 1,000 gap-filling tasks after today.
Owner's test of chainc alone on a 2 TB node submitted (pending). Chain cleaning switched off (owner, decision
table); new mode `only_s1` (tested in the VM).
Restarted with `full no_qc,only_s1` (`ce90e80`): S1 chains done 2026-12-25; TOGA2 S1 failed 2026-12-26 out of
memory in the alignment step, 40 of 540 batches (all 5 and 7 GB jobs) unfinished (`docs/notes.md` 2026-12-26).
Mode `resume_toga2_alignment` added and tested on the mock; its server job could not start (the old server's
maintenance from 2026-12-27, then its end on 2026-12-31).
**Server change (2026-12-26):** the previous server and its storage end on 2026-12-31 (scratch not moved). Saved
by the owner as tar files with sha256 (S1 TOGA2 folder, S1 chains, SpliceAI, step 04, data/raw, query genome, small
files) plus the alligator chain run, to the new server's project storage and the Mac. Code moved to the new
server's settings (partitions, 256 CPUs / 700 GB per node job, 72 h chain attempts, alignment memory per class)
and `scripts/restore_saved_results.sh` (tested on made-up data in the VM), committed (`2e9a5f3`).
New server set up 2026-12-26 by the owner: saved files checked and restored (OK), images fetched and tested (OK),
downloads done (BUSCO lineage copied from the Mac: BUSCO's server down). The S1 resume job could not start: the
account allows only 60,000 CPU-minutes of running jobs (`docs/notes.md` 2026-12-26 evening). Changed: the resume job
asks for 40 CPUs / 250 GB / 24 h (only the 40 failed batches rerun, 1 CPU each); checked in the VM. It then ran but
every batch failed: TOGA2's binary `exon_storage.hdf5` files keep the old server's path, which the restore did not
replace; fixed by `PREVIOUS_PROJECT_DIR` in `refs.env` (extra container bind; `724c1bd`).
**S1 finished 2026-12-26** (steps 06 and 10, unpatched TOGA2 image): all 40 batches rerun, step 10 round-trip OK,
SpliceAI fully used (FI exons 99.6% with a probability, as on the mock; `docs/notes.md` 2026-12-26 night).
Keep `PREVIOUS_PROJECT_DIR` in `refs.env` until the patched S1 is done.
**Plan changed (owner, 2026-12-26):** UTR patch for S1 now, then QC of S1 alone; S2/S3 later, after the owner tidies
the code on the server and tests it with the mock and then S2 (TOGA2's `-k` and the patched image then).
The UTR patch cannot go through TOGA2's own resume (`--resume_from finalize` needs `tmp/`, deleted at the end of a
run; mock test). Instead `scripts/11_patch_utrs.py` (owner chose this option) reruns TOGA2's UTR step (patched) and
GTF conversion on the final files, after reproducing TOGA2's files with the original programs; the UCSC BigBed files
keep the unpatched UTRs. Tested in the VM on a copy of the mock S1 (same BED and GTF as the full patched mock run;
rerun safe; step 10 picks it up). Mode `only_s1` now includes step 08 (S1 + 7 RefSeq comparisons; dry runs OK).
Uncommitted.
Next (owner): commit; on the server `git pull`, copy `data/interim/mock/11_utr_fix/utr_projector_patched` from the
Mac, run step 11 for S1 (`docs/server_run_guide.md`, "Step 11"), then `full only_s1` (step 10 rebuilt + QC; its job
list must not contain `toga2_run`). No mock run on the new server (owner, 2026-12-26). Step 11 rerun with 250 GB (64 GB: out of memory) was not applied:
the patched program also changed ordinary minus-strand projections (patch item 2); step 11 now changes only the pieces
of split genes (owner, 2026-12-27; `docs/notes.md`); rerun and applied (all checks OK). BUSCO memory on the full
data raised (decision table). TOGA2 problems found so far: `docs/toga2_issues.md` (not reported yet).
S1 QC (`full only_s1`): its dry run listed `toga2_run` again (the TOGA2 command differs from the resume run's, a
Snakemake code-change trigger); run it with `--rerun-triggers mtime` (file dates only) after a dry run.
Ran 2026-12-26: all done except 6 of 8 OMArk jobs (the new server's home folder had no OMArk taxonomy database, so
the jobs built it at once and broke each other; `docs/notes.md` 2026-12-27); rerun done, QC table written.
Notebook 09 run on the full data 2026-12-26 by setting `DATASET = "full"` in the notebook on the server (section 8
fails: no S3 yet); a command-line dataset choice and an S3 skip are proposed, not made.
After S1 (plan approved by the owner, 2026-12-26): one file for all SLURM settings (with retries at more memory for
small jobs); UTR patch and summary-bug fix built into the TOGA2 image (+ `-k` as a setting); a removal list of code
no longer used, for the owner to approve (the move from the previous server stays recorded in `docs/notes.md`);
SpliceAI check per TOGA2 class; lock file committed; a run-script option that only lists jobs; a CPU-minute check
against the account limit. Then S2 and S3.
Ask the server's support to raise the CPU-minute limit (TOGA2 S2 needs a 256-CPU job; at 60,000 CPU-minutes such a
job may ask for at most 3.9 h).
S2 started 2026-12-27 with the alligator chains only (`full step05 --rerun-triggers mtime`): restart at gap filling
from the previous server's merged chains (`chains.restart_from_merged_full`), 128 CPUs x 7.5 h attempts; the dry
run must not list the S1 chains. TOGA2 S2 waits for the patched image and the other changes of the plan above.
Uncommitted.

## Analysis steps

Mock runs in the Mac's Lima VM (all tools except FCS-GX), then mock + full runs on the server (PDC Dardel, SLURM),
all via Snakemake, every tool in an Apptainer container. Status below: in this (container) folder.

| Step | Notebook / script | Status | Last run (data) | Notes |
|---|---|---|---|---|
| 00 | `scripts/00_make_mock_data.py` | done (conda project; outputs copied) | 2026-12-08 (full inputs) | 10 Mb C. siamensis region, 42 query scaffolds (10.1 Mb), 10.4 Mb alligator region, 500-gene comparison samples |
| 01 | `workflows/rules/01_assembly_stats.smk` | done, VM | 2026-12-11 (mock) | contiguity, GC, % lowercase; values match NCBI assembly stats |
| 02 | `workflows/rules/02_fcs_gx.smk` | optional, mode `with_fcs`; not used here: NCBI's own FCS-GX screen of the assembly is clean | – | server only (512 GiB) |
| 03 | `workflows/rules/03_repeat_masking.smk` | optional, mode `with_repeat_masking`; not used here: no re-masking | – | steps 04-10 then use the new masking |
| 04 | `workflows/rules/04_prepare_references.smk` | done, VM | 2026-12-11 (mock) | renamed 2bit copies + `toga2.py prepare-input` |
| 05 | `workflows/rules/05_lastz_chains.smk` | done, VM | 2026-12-09 (mock) | make_lastz_chains v3.1.7, 21 min per reference (conda project v2.0.9: ~9 h) |
| 06 | `workflows/rules/06_toga2.smk` | done, VM; S1 done on the server (unpatched image) | 2026-12-26 (full, S1) | SpliceAI + track check + 2 TOGA2 runs + SpliceAI-use check; S1 = C. siamensis run, S2 = alligator run |
| 07 | `workflows/rules/07_toga2_integrate.smk` | done, VM | 2026-12-11 (mock) | `toga2.py integrate` = S3 (called S2 until 2026-12-11); input = each run's BED with UTRs (since 2026-12-11) |
| 08 | `workflows/rules/08_annotation_qc.smk` | done, VM | 2026-12-11 (mock) | BUSCO (proteins + genome), OMArk, TOGA2 classes, gene structure; table `results/tables/<ds>/08_annotation_qc.tsv` |
| 09 | `notebooks/09_summary.ipynb` | done, VM (fresh kernel, 6 s; HTML exported) | 2026-12-11 (mock) | table + 6 figures in `results/figures/<ds>/` |
| 10 | `workflows/rules/10_ncbi_names.smk` | done, VM; S1 done on the server | 2026-12-26 (full, S1) | S1/S2/S3 BED, GTF, pseudogenes, mutations, BigBed with NCBI sequence names; round-trip checked |
| 11 | `notebooks/11_utr_fix.ipynb`, `scripts/11_build_utr_projector.sh`, `scripts/11_run_toga2_patched.sh`, `scripts/11_patch_utrs.py` | notebook done, VM (mock); patch script tested on a mock copy | 2026-12-26 (mock) | check of the TOGA2 patch `workflows/containers/toga2_utr_fragments.patch` (UTRs of genes split across scaffolds) and its application to a finished run; NOT in the TOGA2 image or the workflow |

## Decisions and evidence

Setting names in this table follow the 2026-12-11 renaming: the integrated annotation, called S2 before, is S3.

| Date | Step | Decision | Reason / evidence |
|---|---|---|---|
| 2026-12-08 | all | ~~Develop locally and run every tool that installs on macOS on the mock data; owner runs on server (SLURM, conda, no containers)~~ superseded 2026-12-09 (containers) | bioconda check: most tools have macOS arm64 builds; FCS-GX is Linux-only |
| 2026-12-08 | all | Local budget: 10 threads, 24 GB RAM (`config/params.yaml`) | owner works in parallel; Mac has 18 cores / 48 GB |
| 2026-12-08 | all | Snakemake for orchestration | readable, dry-runs locally; RULES.md section 12 |
| 2026-12-08 | all | One project conda env from hand-written `environment.yml`, created locally and again on the server from the same file; Linux-only tools in a separate server-only file | owner's working model; `mamba env export` files are platform-specific |
| 2026-12-08 | all | Runtime estimate (from–to, per step) for local runs; resource recommendations (CPU/RAM) per tool for the server | owner's request; `docs/resources.md` |
| 2026-12-08 | 06–07 | ~~Only two settings are analysed: C. siamensis only, and C. siamensis + A. mississippiensis via `toga2.py integrate`; no alligator-only setting~~ superseded 2026-12-11 (three settings) | owner's choice; both RefSeq/EGAP annotations; `integrate` needs the alligator run as input |
| 2026-12-11 | 06–10 | Three settings, all analysed and reported: S1 = TOGA2 with C. siamensis T2T (GCF_062067050.1); S2 = TOGA2 with A. mississippiensis rAllMis1 (GCF_030867095.1); S3 = S1 + S2 via `toga2.py integrate` (owner) | the alligator run existed already (input of integrate); S1 vs S2 shows the effect of the reference (distance and reference quality together); costs only step 08/10 jobs |
| 2026-12-08 | 00 | Mock = matched regions: ~10 Mb C. siamensis region, query scaffolds that align to it (minimap2), alligator region found via shared RefSeq gene symbols | random scaffolds + unrelated chromosome would leave TOGA2 with almost no orthologous chains |
| 2026-12-08 | 05 | ~~make_lastz_chains v2.0.9 (binaries from PATH via conda), not v3.x~~ superseded 2026-12-09 | v3.x README requires Docker/Apptainer; v2.0.9 documents a container-free install |
| 2026-12-08 | 00 | Mock region: 10 Mb C. siamensis window with the median protein-coding gene count; query scaffolds kept if >= 50% aligned at MAPQ >= 20 (minimap2 asm10); comparison mock = 500 random genes per annotation | owner-approved; `config/params.yaml` `mock` |
| 2026-12-08 | 00 | The region is aligned TO the query assembly, not the query to the region | the other direction kept 2,792 scaffolds (238 Mb): MAPQ only measures uniqueness within the target, so query repeats looked unique in a 10 Mb target; reversed: 42 scaffolds, 99% of the region covered |
| 2026-12-08 | all | ~~Snakemake builds the per-step tool environments (CONDA_SUBDIR=osx-64 on Apple Silicon)~~ superseded 2026-12-09 (containers) | RepeatModeler, OMArk, AGAT have no Apple Silicon build; one setting instead of hand-made environments |
| 2026-12-08 | 03 | RepeatModeler with -LTRStruct and -srand = params seed; RepeatMasker -xsmall with the de novo library only (adding Dfam families: open) | owner agreed to the plan; seed for reproducibility |
| 2026-12-08 | 01/03 | No re-masking: the existing soft-masking of the query (30.6%) and both references (34.9%, 31.6%) is kept; step 03 is not run on the full data (`genomes_full: []`), its code stays | owner, from the step 01 full-data report |
| 2026-12-08 | 04/06 | All RefSeq protein-coding isoforms are TOGA2 input (gene mapping from the GFF); SpliceAI predictions for the query are used | owner |
| 2026-12-08 | all | Heavy full-data steps (FCS-GX, RepeatModeler/Masker, SpliceAI) start only after an explicit confirmation | owner |
| 2026-12-08 | all | No analysis runs on the server until after the server migration; installing tools and downloading data there is fine | owner: data on the server could be lost; everything is recreated from git + scripts |
| 2026-12-08 | 02 | FCS-GX runs on the server node with 512 GiB RAM / 48 cores (mock and full) | FCS-GX docs; owner confirmed the node exists |
| 2026-12-08 | all | Pinned: TOGA2 v2.0.12 (tag, 2026-12-03), make_lastz_chains v2.0.9, BUSCO 6.1.0, OMArk 0.5.0 + OMAmer 2.1, RepeatModeler 2.0.9, RepeatMasker 4.2.4, AGAT 1.7.0, FCS-GX 0.5.5 | latest releases that solve together; OMAmer 2.2 conflicts with OMArk 0.5.0. Containers (2026-12-09): make_lastz_chains 3.1.7, RepeatModeler 2.0.9 / RepeatMasker 4.2.6 (TE Tools 2.01), OMAmer 2.1.2 (OMArk image); TOGA2 image adds PRANK commit 8f129f5 + IQ-TREE 2.4.0 (as the Mac install) |
| 2026-12-08 | 02 | FCS-GX only; hits reviewed by owner before removal | (FCS-adaptor would now be possible: containers) |
| 2026-12-08 | 01/03 | Assembly already contains lowercase; keep or re-mask decided after the step 01 report, no fixed threshold | masking origin unknown |
| 2026-12-08 | 08 | Metrics: BUSCO proteins (`sauropsida_odb10`), OMArk, TOGA2 classes + gene stats, assembly BUSCO | odb10 = lineage NCBI reports |
| 2026-12-08 | all | Project genomes (references, comparison annotations) in `data/raw/<genome_id>/`; only the query assembly stays in the shared reference folder; BUSCO/OMAmer databases at paths from `refs.env` | owner: the shared folder is for genomes used in many projects |
| 2026-12-08 | all | Downloads with curl from the NCBI FTP site (not the `datasets` CLI): resumable, checked against NCBI's md5 lists; script runs in the background, survives terminal/SSH close | owner's request; `scripts/download_data.sh` |
| 2026-12-08 | 08 | OMAmer database `LUCA.h5` (OMArk's default; not the smaller `Metazoa.h5`), pinned to Zenodo record 20814376 (OMA May 2026, 9.9 GB) | owner's choice; same database on both machines (`omabrowser.org/All/LUCA.h5` always serves the newest) |
| 2026-12-08 | 08–09 | Comparison set = the 7 NCBI RefSeq crocodilian annotations; BUSCO/OMArk recomputed uniformly, NCBI-reported values kept as an extra column | `metadata/genomes.tsv`; NCBI BUSCO versions differ (4.0.2–5.7.1) |
| 2026-12-09 | 05 | ~~make_lastz_chains v2.0.9 patched to keep soft-masking~~ superseded: v3.1.7 reads the .2bit directly | mock: 0% lowercase reached LASTZ, 26x repeat hits; `docs/notes.md` |
| 2026-12-09 | 06 | CESAR patched: profile-path buffer 256 -> 1024 bytes, bounded writes | 2/150 mock CESAR jobs crashed; on Linux the overflow could corrupt silently |
| 2026-12-09 | 08 | BUSCO run with `--opt-out-run-stats` (no usage statistics sent) | BUSCO 6 otherwise reports runs to its developers |
| 2026-12-09 | all | Heavy full-data jobs need `heavy_confirmed=yes`, given only by `scripts/run_workflow.sh` after y/N | owner asked to be asked before heavy steps |
| 2026-12-09 | all | Switch to containers (Apptainer on the server, prebuilt images where they exist) | owner: server has Apptainer; Mac tool builds cost most setup time; no speed cost on Linux |
| 2026-12-09 | all | Rebuild in a new project folder; local mock runs in a Lima VM (Ubuntu arm64, Apptainer 1.6, amd64 images via Rosetta); server = PDC Dardel (Apptainer, sandbox images only) | owner: avoid legacy issues; Dardel cannot run SIF files (nosuid) |
| 2026-12-09 | all | Images pinned by sha256 digest (`config/containers.yaml`); BUSCO 6.1.0, OMArk 0.5.0, FCS-GX 0.5.5 from BioContainers, Dfam TE Tools 2.01, make_lastz_chains 3.1.7 (Hiller lab); AGAT dropped (no rule used it) | same bytes on both machines |
| 2026-12-09 | 04–07 | Own TOGA2 2.0.12 image (`workflows/containers/toga2.def`): same build as the tested Mac install + CESAR patch (owner; upstream issue reports possibly later) | the developers' image stops at 2.0.10 (2.0.11 changed prepare-input, 2.0.12 fixed CESAR memory) |
| 2026-12-09 | 05 | make_lastz_chains v3.1.7, not v4.0.0 (owner) | v4.0.0 is a rewrite released 2026-12-08, untested here |
| 2026-12-09 | all | Lima VM recreated with only the project folder (writable), `~/Server/ref_sequences` and `~/Server/databases` (read-only) mounted; `refs.env` moved to `~/Server/ref_sequences/` with full paths | owner: the first VM saw the whole Mac home incl. `~/.ssh` |
| 2026-12-09 | 06 | ~~SpliceAI memory per chunk stays at the tool default (24 GB) until the mock run is measured~~ superseded 2026-12-10 | one node = 220 GB, i.e. 9 chunks at once |
| 2026-12-10 | 06 | ~~SpliceAI memory per chunk on the full data: 12 GB (`spliceai.memory_limit_gb_full`; owner, "to be safe")~~ superseded 2026-12-16 | mock: largest SpliceAI process 3.3 GB; 18 chunks at once on one node |
| 2026-12-16 | 06 | SpliceAI memory per job on the full data: 4 GB (owner; full rerun planned) | full run at 12 GB: 18 jobs at once, ~36 of 128 CPUs busy, predictions 7.8 h; ~3.4 GB per job; 4 GB → 55 at once |
| 2026-12-09 | 02 | FCS-GX: `run_gx.py` is called without `--phone-home-label`, so no usage report is sent; `fcs.py`'s off-switch variables set as well; `fetch_containers.sh` fails if the image's reporting code changes | read in the 0.5.5 image (`docs/notes.md` 2026-12-09) |
| 2026-12-09 | 06 | TOGA2 and SpliceAI run inside their container with Nextflow's local executor, one SLURM job on one node each (128 CPUs / 220 GB proposed) | TOGA2 cannot submit SLURM jobs from inside a container without host SLURM binds (developers' README) |
| 2026-12-09 | 03 | No step 03 at all, also not on the mock (owner) | existing soft-masking kept |
| 2026-12-09 | 02 | ~~FCS-GX on the full data only, on the server (owner)~~ superseded 2026-12-11 | needs the 470 GiB database / 512 GiB node |
| 2026-12-11 | 07 | S3 keeps UTRs: `integrate` gets each run's `query_annotation.with_utrs.bed` instead of the CDS-only BED (owner) | S3 had 0 transcripts with UTR (S1: 126/148), needed for a 3' assay (Visium HD 3'); TOGA2's help allows either file; mock: same projections, CDS and proteins, 136/154 with UTR |
| 2026-12-11 | 02 | No own contamination screen; methods cite NCBI's FCS-GX screen of the query (owner) | `GCA_038503035.1_ASM3850303v1_fcs_report.txt` on the NCBI FTP site: FCS-GX run 2023-08-30 (db 2023-01-24), no sequence flagged, 97% of the assembly assigned to reptiles/birds; the 512 GiB server is down and the new one has 251 GB |
| 2026-12-11 | 06 | Keep OpenSSL 1.1.1w (end-of-life) in the TOGA2 image (owner) | used only by bigWigToWig reading local SpliceAI files, no network |
| 2026-12-11 | 07 | Integrate settings confirmed: C. siamensis priority in ties, accepted classes FI,I,PI,UL; stated in `docs/methods.md` (owner) | tool default classes |
| 2026-12-11 | 08 | TOGA2 classes counted per query gene (class of its best projection), all settings alike; stated in `docs/methods.md` (owner) | integrate writes no loss table; TOGA2's per-reference-gene table (S1 only) differs slightly (mock: 58 vs 57 genes) |
| 2026-12-11 | 06 | Follow the TOGA2 developers: equiprobable CESAR profile for non-canonical U12 acceptors, passed as `--cesar_non_canon_u12_acceptor` (owner) | developers' default since v2.0.8 (`test_input/hg38/TOGA2/currentAnnotation/CESAR2.0_profiles/README.md`); prepare-input writes its own computed profile under that name (used until now) and the equiprobable one as `equiprobable_acceptor.tsv` (same md5 as the developers' file) |
| 2026-12-11 | 04 | Reference isoforms: `relative_length_threshold` 0.5 instead of 0.8 (owner) | full references: keeps 99% of isoforms (0.8: 95%); 0 rejected by owner (very short isoforms) |
| 2026-12-11 | 08 | TOGA2 proteomes for BUSCO/OMArk: only FI,I,PI,UL projections (owner; `proteome.toga2_classes`) | lost/missing projections can carry stops or gaps; RefSeq protein files have none |
| 2026-12-11 | 07/10 | UCSC browser files: S3 decorator track enabled (step 07 now passes each run's decorator to integrate); step 10 rebuilds the annotation + decorator BigBed with NCBI names (owner asked) | the empty S3 decorator was our step 07 input, not TOGA2 |
| 2026-12-11 | 09 | Figure list confirmed (`docs/project_context.md`); no NCBI-reported BUSCO column, no N50 vs BUSCO figure (owner) | all proteomes computed the same way |
| 2026-12-11 | 06 | TOGA2 companion data not checked (owner) | the query is almost certainly not in it; reference inputs are cheap to compute |
| 2026-12-11 | all | One run command: `bash scripts/run_workflow.sh <mock|full> [mode]`; default target `all` = steps 01, 04–08, 10; modes `no_qc` (without 01, 08), `no_ncbi_naming` (without 10), `no_spliceai_check` (check before TOGA2 only writes "not checked"; count after TOGA2 left out); no_* combinable with commas (owner) | before: several targets after the dataset, passed on to Snakemake by accident; dry runs of every mode checked (mock) |
| 2026-12-11 | 02/03 | Steps 02 and 03 are opt-in modes `with_fcs` / `with_repeat_masking` (comma-joined for both), never in `all`; the user checks the assembly's contamination report and the step 01 masking check (`step01` target, run alone) beforehand; with `with_repeat_masking` steps 04-10 use the new masking (owner) | without the wiring the mode would compute a masking nothing uses |
| 2026-12-11 | all | ruff line length 120, set in `ruff.toml` (owner); otherwise ruff 0.16's default rules, except BLE001 (agent; scripts catch every error on purpose to write the failure report, RULES.md section 12) | the style the code is written in; without a config ruff uses 88 |
| 2026-12-12 | 05 | make_lastz_chains = one job per reference with Nextflow's local executor (server: one SLURM job, whole node, `long`, 7 days; mock: local budget in `shared`); `chains.executor`/`cluster_queue` removed (owner) | its SLURM mode queued ~1,000 jobs per reference (job arrays of 500) and hit the server's per-user job limit (mock); also ran the Nextflow head on the login node. Same pipeline parameters, so same chains |
| 2026-12-13 | 05 | Full-data chains: 12 h attempts in the whole-node partition, up to 20, each continuing with the finished tasks (owner) | the project's limit on CPUs x requested minutes of running jobs (432,000) never started the 7-day jobs; 2 x 256 x 720 fits both references at once |
| 2026-12-16 | 05 | Chain task requests replaced (compute only): LASTZ 1.6 GB x attempt / 10 h, gap filling 2 GB x attempt / 6 h, chain scoring 8 GB x attempt, chaining steps 10 h (`chains.task_resources`; owner) | full run 2026-12-14: 9 tasks at once, 199 of 214 LASTZ tasks killed at 30 min, retries never started; measured LASTZ peak 1.2 GB; 8,020 tasks for C. siamensis |
| 2026-12-23 | 05 | Gap filling 1.6 GB per task (was 2 GB) and 13.5 h attempts (was 12 h) (owner) | full, both references: peak 1.1 GB (trace rounds to 0.1 GB), 1 CPU, ~185 min per task; 330 -> 512 tasks per attempt; resume checked on the mock (`docs/notes.md` 2026-12-23) |
| 2026-12-24 | 05 | Chain cleaning (chainc) off, `skip_clean_chain: true`; gap-filled chains filtered at score 1000 by step 05 instead (owner) | chainc killed 10x (out of memory) in a 220 GB job, input 19 GB compressed; the 2 TB test had not started; a [custom] deviation (`docs/notes.md` 2026-12-24). Owner's 2 TB test result still useful for a report to the developers (issue #124) |
| 2026-12-24 | 05–06 | Mode `only_s1`: S1 alone first, the alligator later (owner) | the two references share the project's CPU-minute limit; S1 gets TOGA2 sooner |
| 2026-12-26 | 06 | Alignment memory in total per class on the full data: 5 GB class 85 GB, 7 GB class 119 GB (17 jobs each); S1 continued with TOGA2's resume of the 40 failed batches, mode `resume_toga2_alignment` (owner, option 1) | each class's Nextflow had the whole 220 GB: ~459 GB planned, OUT_OF_MEMORY at 211 GB; the resume keeps the 500 finished batches; mock: identical outputs (`docs/notes.md` 2026-12-26) |
| 2026-12-26 | all | Move to the new server (the previous one ends 2026-12-31); S1 results restored and continued (TOGA2 resume of the 40 failed batches, same TOGA2 SIF as before); alligator chains recomputed (owner: move and save; recomputing the alligator: agent proposal, owner to confirm) | saved files checked by sha256; restored without Snakemake records, so file dates decide; restore tested on made-up data (`docs/notes.md` 2026-12-26) |
| 2026-12-26 | 05–06 | New server settings: partitions `cpu` / `fat`, one node job 256 CPUs / 700 GB, chain attempts 72 h (up to 4), CESAR alignment memory per class 340/115/112/50/45 GB (agent proposal, owner to confirm) | nodes 256 CPUs / ~755 GiB, 3-day limit, no CPU-minute limit on the account; classes run at once, 662 GB together |
| 2026-12-26 | 06 | Mode `resume_toga2_alignment`: TOGA2 job of 40 CPUs / 250 GB / 24 h with matching Nextflow settings (`06_toga2_nextflow_config/resume/`); normal runs keep 256 / 700 GB (owner) | new server account: 60,000 CPU-minutes of running jobs (256 x 24 h never starts); each alignment batch runs on 1 CPU, only the 40 failed ones rerun; results unchanged |
| 2026-12-26 | 08/11 | S1: UTR patch applied to the finished run's BED with UTRs and GTF by rerunning TOGA2's UTR step (patched) and GTF conversion (`scripts/11_patch_utrs.py`); UCSC BigBed files stay unpatched; then QC of S1 alone (mode `only_s1` now includes step 08). S2/S3 later, with the patched image and `-k` (owner) | TOGA2 removed `tmp/`, so `--resume_from finalize` fails (mock test); a full rerun needs 256-CPU jobs (account limit); checks: unpatched programs reproduce TOGA2's files, coding unchanged (mock) |
| 2026-12-27 | 11 | UTRs added ONLY to the pieces of genes split across scaffolds; every other projection keeps TOGA2's line, also where the patched program's minus-strand fix (patch item 2) would change it (owner; confirmed after the explanation: keep it so). The image patch for S2/S3 follows the same rule (item 2 only for split pieces) | server: the patched program changed ordinary minus-strand projections too (all item 2: only one terminal exon present, UTR only gained, coding unchanged) |
| 2026-12-27 | 05 | Chain cleaning stays off for both references; a full rerun with cleaning may follow later, keeping the results without it (owner) | S1 and S2 processed alike; the new server's ~3 TB nodes would make cleaning possible, untested |
| 2026-12-27 | 05 | Alligator chains restarted at gap filling from the previous server's merged chains (`chains.restart_from_merged_full`); chain job 128 CPUs x 7.5 h, 500 GB, up to 8 attempts (owner asked for a setup that runs here) | the old run's finished tasks are tied to the old paths; account limit 60,000 CPU-minutes; mock: identical gap-filled chains (`docs/notes.md` 2026-12-27) |
| 2026-12-13 | 08 | ~~Skip BUSCO genome mode (owner)~~ superseded 2026-12-26; never implemented or recorded until 2026-12-26 | previous server counted memory as CPUs (0.93 GB per CPU): 64 GB x 24 h next to whole-node chain jobs |
| 2026-12-26 | 08 | BUSCO genome mode kept; BUSCO memory on the full data: proteins 32 GB (was 8), genome mode 96 GB (was 16) and 24 h (was 3 days); mock unchanged (owner) | all 7 RefSeq protein-mode jobs killed at 8 GB (2026-12-13); no whole-node jobs run now; 24 h fits the CPU-minute limit even if memory counts as CPUs; compute only |
| 2026-12-21 | 06 | ~~TOGA2 UTR patch goes into the image only after the full unpatched run is finished and its UTRs are analysed; then TOGA2 is rerun (owner)~~ superseded 2026-12-26 for S1 | shows the size of the problem on the full data and gives a before/after comparison; mock: notebook 11 |
| 2026-12-09 | 10 | New step 10: final files of every setting with the query's NCBI sequence names (owner asked) | step 04 renames '.' -> '_' for TOGA2 |
| 2026-12-09 | 06 | TOGA2 image keeps TOGA2's own bigWigToWig (UCSC v489, sha256-checked) with Ubuntu libs + OpenSSL 1.1.1w/libiconv from conda-forge (`ucsc_libs`); `toga2.py spliceai` run without `-nc` | conda's bigWigToWig 482 lacks `-bed`, so TOGA2 silently ran without SpliceAI; `-nc` without exec script runs `nextflow None` (TOGA2 2.0.12 bugs, `docs/notes.md`) |
| 2026-12-09 | 06 | Full data: TOGA2 runs stop if TOGA2 cannot read the SpliceAI tracks (`06_check_spliceai_tracks.py --stop-if-unreadable`); every run reports how many splice sites have SpliceAI support | silent failure seen above |

## Environment and verification

- Software: `environment.yml` (croc_toga2: Snakemake, Nextflow, Python) + container images (`config/containers.yaml`),
  fetched and tested by `scripts/fetch_containers.sh`. Mac VM (2026-12-09): Python 3.12.16, Snakemake 9.24.0,
  Nextflow 25.10.4, Apptainer 1.6.0; images BUSCO 6.1.0, OMArk 0.5.0 + OMAmer 2.1.2, RepeatMasker 4.2.6,
  RepeatModeler 2.0.9, FCS-GX run_gx.py (0.5.5 image), lastz 1.04.52, TOGA2 v2.0.12 (Nextflow 26.10.7 inside,
  PRANK 8f129f5, IQ-TREE 2.4.0). Lock file: not yet.
- Checked (2026-12-09, Mac, agent): Snakemake dry run mock `step02 step03 step08` = 55 jobs, full `step02 step08`
  resolves (placeholder paths); generated shell commands inspected; YAML, bash and Python syntax.
- `environment.yml` solves (dry run, 2026-12-09) for linux-aarch64 (Mac VM) and linux-64 (Dardel): Nextflow 25.10.4.
- Checked (2026-12-09, Mac VM, agent): all images start; make_lastz_chains v3.1.7 test data under Nextflow 25.10.4
  + Apptainer: OK; `toga2.py test` in the TOGA2 image: OK; FCS-GX image sends no usage report as we call it.
  TOGA2 image rebuilt with bigWigToWig v489 (`logs/fetch_containers_2026-12-09_1954_report.md`, all OK).
- Mock run in the VM (2026-12-09): steps 04–08 + 10 OK; SpliceAI track check OK (`results/tables/mock/06_*`),
  SpliceAI used by both TOGA2 runs; step 10 round-trip check OK. Runtimes in `docs/resources.md`.
- Not verified: Dardel (sandbox images, SLURM), PRANK/IQ-TREE on real gene trees (found by TOGA2, but no mock gene
  needed them), FCS-GX on data (server only).
- pre-commit (2026-12-11): run by the owner; remaining ruff findings fixed by the agent, `ruff check` and
  `ruff format --check` pass; reformatted scripts give identical outputs (QC table, proteomes S1/S3, step 10).
- TOGA2 UTR patch (2026-12-21, Mac VM): all checks of notebook 11 pass on the mock data. Not verified: full data;
  patched image not built.

## Open questions

Undecided points. Agents flag these; they don't resolve them. Each question stands on its own: the choice,
why it matters, the options and their effect, and a recommendation.

- None at the moment.
