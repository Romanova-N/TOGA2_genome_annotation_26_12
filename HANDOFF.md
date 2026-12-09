# Project handoff

Current state of the project, so the next session (agent or person) can continue without reading old chats.
Keep it short and current: rewrite sections instead of appending. The dated history goes in `docs/notes.md`.
State facts that can be verified, and link the notebook, script or report that supports them.
This file is in git: no unpublished results in detail, no sample-level details, no private paths or credentials.
Sensitive details go in `docs/project_context.private.md`.

## Current state

Steps 00–09 run end to end on the **mock data** on the Mac (2026-12-09): the whole Snakemake workflow (`step08`) plus
the notebook code of step 09. Mock numbers only test the code. Software and data were set up on the Mac on
2026-12-08 (`logs/install_tools_2026-12-08_1156_report.md`, `logs/download_data_2026-12-08_1544_report.md`).
Two upstream bugs found on mock and patched in `scripts/install_tools.sh` (details `docs/notes.md` 2026-12-09):
make_lastz_chains v2.0.9 ignored soft-masking; CESAR overflowed a 256-byte buffer on long profile paths.
Step 02 (FCS-GX) written and dry-run only (Linux-only tool). Step 03 code kept, not run (no re-masking decided).
Nothing has run on the server. Full-data heavy jobs are gated: `scripts/run_workflow.sh` asks y/N first.

## Next step

Owner: review this session's work (summary in the chat of 2026-12-09; decisions to confirm below), then on the server:
rerun `scripts/install_tools.sh` (applies both patches), mock run, then full run, following
`docs/server_run_guide.md`. Notebook 09 HTML still to be made (kernel start was blocked in the agent's sandbox).

## Analysis steps

Mock runs locally (all tools that install on macOS; FCS-GX only on the server), then mock + full runs on the server
(SLURM, conda, no containers), all via Snakemake.

| Step | Notebook / script | Status | Last run (data) | Notes |
|---|---|---|---|---|
| 00 | `scripts/00_make_mock_data.py` | done (Mac) | 2026-12-08 (full inputs) | 10 Mb C. siamensis region, 42 query scaffolds (10.1 Mb), 10.4 Mb alligator region, 500-gene comparison samples |
| 01 | `workflows/rules/01_assembly_stats.smk` | done (Mac: mock + full) | 2026-12-08 | contiguity, GC, % lowercase; values match NCBI assembly stats |
| 02 | `workflows/rules/02_fcs_gx.smk` | written, dry run only | – | report only; cleaning rule after owner review; needs FCS-GX database on the server |
| 03 | `workflows/rules/03_repeat_masking.smk` | skipped on full data (decision) | – | code kept; not run on mock |
| 04 | `workflows/rules/04_prepare_references.smk` | done (Mac: mock) | 2026-12-08 | renamed 2bit copies + `toga2.py prepare-input` |
| 05 | `workflows/rules/05_lastz_chains.smk` | done (Mac: mock) | 2026-12-09 | patched make_lastz_chains; ~9 h on the Mac |
| 06 | `workflows/rules/06_toga2.smk` | done (Mac: mock) | 2026-12-09 | SpliceAI + 2 TOGA2 runs; S1 = C. siamensis run |
| 07 | `workflows/rules/07_toga2_integrate.smk` | done (Mac: mock) | 2026-12-09 | `toga2.py integrate` = S2 |
| 08 | `workflows/rules/08_annotation_qc.smk` | done (Mac: mock) | 2026-12-09 | BUSCO (proteins + genome), OMArk, TOGA2 classes, gene structure; table `results/tables/<ds>/08_annotation_qc.tsv` |
| 09 | `notebooks/09_summary.ipynb` | code runs (Mac: mock), HTML not yet | 2026-12-09 | table + 6 figures in `results/figures/<ds>/` |

## Decisions and evidence

| Date | Step | Decision | Reason / evidence |
|---|---|---|---|
| 2026-12-08 | all | Develop locally and run every tool that installs on macOS on the mock data (test levels 1–3); owner runs on server (SLURM, conda, no containers) | bioconda check: most tools have macOS arm64 builds; FCS-GX is Linux-only |
| 2026-12-08 | all | Local budget: 10 threads, 24 GB RAM (`config/params.yaml`) | owner works in parallel; Mac has 18 cores / 48 GB |
| 2026-12-08 | all | Snakemake for orchestration | readable, dry-runs locally; RULES.md section 12 |
| 2026-12-08 | all | One project conda env from hand-written `environment.yml`, created locally and again on the server from the same file; Linux-only tools in a separate server-only file | owner's working model; `mamba env export` files are platform-specific |
| 2026-12-08 | all | Runtime estimate (from–to, per step) for local runs; resource recommendations (CPU/RAM) per tool for the server | owner's request; `docs/resources.md` |
| 2026-12-08 | 06–07 | Only two settings are analysed: S1 = C. siamensis T2T only (GCF_062067050.1); S2 = C. siamensis + A. mississippiensis rAllMis1 (GCF_030867095.1) via `toga2.py integrate`. No alligator-only setting | owner's choice; both RefSeq/EGAP annotations; `integrate` needs the alligator run as input |
| 2026-12-08 | 00 | Mock = matched regions: ~10 Mb C. siamensis region, query scaffolds that align to it (minimap2), alligator region found via shared RefSeq gene symbols | random scaffolds + unrelated chromosome would leave TOGA2 with almost no orthologous chains |
| 2026-12-08 | 05 | make_lastz_chains v2.0.9 (binaries from PATH via conda), not v3.x | v3.x README requires Docker/Apptainer; v2.0.9 documents a container-free install |
| 2026-12-08 | 00 | Mock region: 10 Mb C. siamensis window with the median protein-coding gene count; query scaffolds kept if >= 50% aligned at MAPQ >= 20 (minimap2 asm10); comparison mock = 500 random genes per annotation | owner-approved; `config/params.yaml` `mock` |
| 2026-12-08 | 00 | The region is aligned TO the query assembly, not the query to the region | the other direction kept 2,792 scaffolds (238 Mb): MAPQ only measures uniqueness within the target, so query repeats looked unique in a 10 Mb target; reversed: 42 scaffolds, 99% of the region covered |
| 2026-12-08 | all | Snakemake builds the per-step tool environments itself (`.snakemake/conda/`); on Apple Silicon the Snakefile sets CONDA_SUBDIR=osx-64, so all of them are Intel builds there | RepeatModeler, OMArk, AGAT have no Apple Silicon build; one setting instead of hand-made environments |
| 2026-12-08 | 03 | RepeatModeler with -LTRStruct and -srand = params seed; RepeatMasker -xsmall with the de novo library only (adding Dfam families: open) | owner agreed to the plan; seed for reproducibility |
| 2026-12-08 | 01/03 | No re-masking: the existing soft-masking of the query (30.6%) and both references (34.9%, 31.6%) is kept; step 03 is not run on the full data (`genomes_full: []`), its code stays | owner, from the step 01 full-data report |
| 2026-12-08 | 04/06 | All RefSeq protein-coding isoforms are TOGA2 input (gene mapping from the GFF); SpliceAI predictions for the query are used | owner |
| 2026-12-08 | all | Heavy full-data steps (FCS-GX, RepeatModeler/Masker, SpliceAI) start only after an explicit confirmation | owner |
| 2026-12-08 | all | No analysis runs on the server until after the server migration; installing tools and downloading data there is fine | owner: data on the server could be lost; everything is recreated from git + scripts |
| 2026-12-08 | 02 | FCS-GX runs on the server node with 512 GiB RAM / 48 cores (mock and full) | FCS-GX docs; owner confirmed the node exists |
| 2026-12-08 | all | Pinned: TOGA2 v2.0.12 (tag, 2026-12-03), make_lastz_chains v2.0.9, BUSCO 6.1.0, OMArk 0.5.0 + OMAmer 2.1, RepeatModeler 2.0.9, RepeatMasker 4.2.4, AGAT 1.7.0, FCS-GX 0.5.5 | latest releases that solve together; OMAmer 2.2 conflicts with OMArk 0.5.0 |
| 2026-12-08 | 02 | FCS-GX only (FCS-adaptor is container-only); hits reviewed by owner before removal | no containers on server |
| 2026-12-08 | 01/03 | Assembly already contains lowercase; keep or re-mask decided after the step 01 report, no fixed threshold | masking origin unknown |
| 2026-12-08 | 08 | Metrics: BUSCO proteins (`sauropsida_odb10`), OMArk, TOGA2 classes + gene stats, assembly BUSCO | odb10 = lineage NCBI reports |
| 2026-12-08 | all | Project genomes (references, comparison annotations) in `data/raw/<genome_id>/`; only the query assembly stays in the shared reference folder; BUSCO/OMAmer databases at paths from `refs.env` | owner: the shared folder is for genomes used in many projects |
| 2026-12-08 | all | Downloads with curl from the NCBI FTP site (not the `datasets` CLI): resumable, checked against NCBI's md5 lists; script runs in the background, survives terminal/SSH close | owner's request; `scripts/download_data.sh` |
| 2026-12-08 | 08 | OMAmer database `LUCA.h5` (OMArk's default; not the smaller `Metazoa.h5`), pinned to Zenodo record 20814376 (OMA May 2026, 9.9 GB) | owner's choice; same database on both machines (`omabrowser.org/All/LUCA.h5` always serves the newest) |
| 2026-12-08 | 08–09 | Comparison set = the 7 NCBI RefSeq crocodilian annotations; BUSCO/OMArk recomputed uniformly, NCBI-reported values kept as an extra column | `metadata/genomes.tsv`; NCBI BUSCO versions differ (4.0.2–5.7.1) |
| 2026-12-09 | 05 | make_lastz_chains v2.0.9 patched to keep soft-masking (2 lines); **owner to confirm** (alternative: v2.0.8) | mock: 0% lowercase reached LASTZ, 26x repeat hits; `docs/notes.md` |
| 2026-12-09 | 06 | CESAR patched: profile-path buffer 256 -> 1024 bytes, bounded writes | 2/150 mock CESAR jobs crashed; on Linux the overflow could corrupt silently |
| 2026-12-09 | 08 | BUSCO run with `--opt-out-run-stats` (no usage statistics sent) | BUSCO 6 otherwise reports runs to its developers |
| 2026-12-09 | all | Heavy full-data jobs need `heavy_confirmed=yes`, given only by `scripts/run_workflow.sh` after y/N | owner asked to be asked before heavy steps |
| 2026-12-09 | all | Switch to containers (Apptainer on the server, prebuilt images where they exist); rebuild planned later, not started | owner: server has Apptainer; Mac tool builds cost most setup time; no speed cost on Linux |

## Environment and verification

- Environments: `environment.yml` (croc_toga2) + `workflows/envs/*.yml`; all solve on osx-arm64 and linux-64
  (dry-run 2026-12-08; AGAT, OMArk, RepeatModeler only as osx-64 builds on the Mac). Lock files: not yet.
- Last checks run (2026-12-09, Mac): `step08` on mock, all rules OK; notebook 09 code run as a script, OK (Jupyter
  kernel could not start in the agent's sandbox); full-data dry run of `step02 step08` resolves (48 jobs).
- Not verified: anything on Linux/SLURM; FCS-GX; the y-path of `scripts/run_workflow.sh`; `pre-commit` (not run:
  without a ruff line-length setting, ruff-format would rewrap all Python files to 88 columns).

## Open questions

Undecided points. Agents flag these; they don't resolve them.

- Sequence names: step 04 uses renamed copies ('.' -> '_') with a rename table; translating final outputs back to
  NCBI names is not written yet (needed for the full-data deliverables).
- make_lastz_chains: keep the 2-line soft-masking patch to v2.0.9, or use v2.0.8 unpatched? (agent: patch)
- Isoforms: `toga2.relative_length_threshold: 0.8` (prepare-input default) drops isoforms with CDS < 0.8 x the
  longest. Owner decided "all isoforms": keep the default or set 0 to keep every isoform?
- Integrate (S2): priority C. siamensis first, accepted classes FI,I,PI,UL (agent's proposal; `config/params.yaml`).
- Step 08 proteomes: TOGA2 lost/missing genes are currently included (all genes in `query_genes.tsv`; the lost
  ones can carry internal stops). Keep, or only FI/I/PI/UL for BUSCO/OMArk?
- Step 08 TOGA2 classes: counted per query gene (class of its best projection) for both S1 and S2, because
  integrate writes no loss table. TOGA2's own per-reference-gene table exists for S1 only and differs slightly
  (mock: 58 reference genes vs 57 query genes). Accept this definition?
- CESAR profile for non-canonical U12 acceptors: the TOGA2 developers use an equiprobable profile since v2.0.8
  (`test_input/CESAR2.0_profiles/README.md`); prepare-input does not set it. Follow them or keep the default?
- TOGA2 companion data: TOGA2 can use precomputed intron classes / SpliceAI tracks for genomes in its companion
  dataset (hgdownload.soe.ucsc.edu); check whether rAllMis1 or Csi_T2T_1.0 are included before computing them.
- Server: SLURM partition name for TOGA2/chains (`cluster_queue: batch` is a placeholder); internet access for the
  NCBI taxonomy (OMArk, once) and databases; is the FCS-GX database already there?
- FCS-GX hits: which actions to apply (after the step 02 report); the cleaning rule is not written yet.
- Not implemented yet: NCBI-reported BUSCO values as an extra column; contig N50 vs BUSCO figure (comparison
  genomes not downloaded); figure list to confirm (proposal in `docs/project_context.md`).
- ruff: add `line-length = 120` (the style used so far) before the first `pre-commit run`?
