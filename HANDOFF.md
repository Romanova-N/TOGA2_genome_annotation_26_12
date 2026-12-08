# Project handoff

Current state of the project, so the next session (agent or person) can continue without reading old chats.
Keep it short and current: rewrite sections instead of appending. The dated history goes in `docs/notes.md`.
State facts that can be verified, and link the notebook, script or report that supports them.
This file is in git: no unpublished results in detail, no sample-level details, no private paths or credentials.
Sensitive details go in `docs/project_context.private.md`.

## Current state

Context files done (2026-12-08); git repository on GitHub. Stage A (software) done on the Mac:
`scripts/install_tools.sh` ran OK (`logs/install_tools_2026-12-08_1156_report.md`): environments created, TOGA2
v2.0.12 built and its test run finished, make_lastz_chains v2.0.9 test produced a final chain file. Not yet run on
the server. Stage B: `scripts/download_data.sh` written and tested on a small subset (one comparison genome,
BUSCO lineage, a 52 MB OMAmer file) in a scratch copy; the real download has not been run yet. No analysis code yet.

## Next step

Owner: set `BUSCO_DOWNLOADS_DIR` and `OMAMER_DB` in `~/refs.env`, run `bash scripts/download_data.sh` on the
Mac (~13 GB), then fill the md5 column of `data/README.md` from `logs/download_data_files.tsv`.
Then stage C (step 00 mock data). The server install (`scripts/install_tools.sh` on Linux) can be done any time.
Local mock run estimate and server resource recommendations: `docs/resources.md` (to be updated with measured times).

## Analysis steps

Mock runs locally (all tools that install on macOS; FCS-GX only on the server), then mock + full runs on the server (SLURM, conda, no containers), all via Snakemake.

| Step | Notebook / script | Status | Last run (data) | Notes |
|---|---|---|---|---|
| 00 | `scripts/00_make_mock_data.*` | planned | – | matched regions: C. siamensis region → query scaffolds (minimap2) → alligator region (shared gene symbols) |
| 01 | `workflows/` rule `01_assembly_stats_masking` | planned | – | contiguity stats, % lowercase overall/per scaffold |
| 02 | `workflows/` rule `02_fcs_gx` | planned | – | report only; cleaning after owner review |
| 03 | `workflows/` rule `03_repeat_masking` | planned, conditional | – | RepeatModeler + RepeatMasker, only if 01 shows it is needed |
| 04 | `workflows/` rule `04_prepare_references` | planned | – | `toga2.py prepare-input`, 2bit (inputs from `scripts/download_data.sh`) |
| 05 | `workflows/` rule `05_lastz_chains` | planned | – | `make_lastz_chains` v2.0.9, query vs each reference |
| 06 | `workflows/` rule `06_toga2` | planned | – | C. siamensis run = setting S1; A. mississippiensis run = intermediate for S2 only, not reported |
| 07 | `workflows/` rule `07_toga2_integrate` | planned | – | `toga2.py integrate` of both runs = setting S2 |
| 08 | `workflows/` rule `08_annotation_qc` | planned | – | BUSCO, OMArk, TOGA2 classes, gene stats; also the 7 RefSeq proteomes |
| 09 | `notebooks/09_summary.ipynb` | planned | – | summary table + figures |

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
| 2026-12-08 | 02 | FCS-GX runs on the server node with 512 GiB RAM / 48 cores (mock and full) | FCS-GX docs; owner confirmed the node exists |
| 2026-12-08 | all | Pinned: TOGA2 v2.0.12 (tag, 2026-12-03), make_lastz_chains v2.0.9, BUSCO 6.1.0, OMArk 0.5.0 + OMAmer 2.1, RepeatModeler 2.0.9, RepeatMasker 4.2.4, AGAT 1.7.0, FCS-GX 0.5.5 | latest releases that solve together; OMAmer 2.2 conflicts with OMArk 0.5.0 |
| 2026-12-08 | 02 | FCS-GX only (FCS-adaptor is container-only); hits reviewed by owner before removal | no containers on server |
| 2026-12-08 | 01/03 | Assembly already contains lowercase; keep or re-mask decided after the step 01 report, no fixed threshold | masking origin unknown |
| 2026-12-08 | 08 | Metrics: BUSCO proteins (`sauropsida_odb10`), OMArk, TOGA2 classes + gene stats, assembly BUSCO | odb10 = lineage NCBI reports |
| 2026-12-08 | all | Project genomes (references, comparison annotations) in `data/raw/<genome_id>/`; only the query assembly stays in the shared reference folder; BUSCO/OMAmer databases at paths from `refs.env` | owner: the shared folder is for genomes used in many projects |
| 2026-12-08 | all | Downloads with curl from the NCBI FTP site (not the `datasets` CLI): resumable, checked against NCBI's md5 lists; script runs in the background, survives terminal/SSH close | owner's request; `scripts/download_data.sh` |
| 2026-12-08 | 08 | OMAmer database `LUCA.h5` (OMArk's default; not the smaller `Metazoa.h5`), pinned to Zenodo record 20814376 (OMA May 2026, 9.9 GB) | owner's choice; same database on both machines (`omabrowser.org/All/LUCA.h5` always serves the newest) |
| 2026-12-08 | 08–09 | Comparison set = the 7 NCBI RefSeq crocodilian annotations; BUSCO/OMArk recomputed uniformly, NCBI-reported values kept as an extra column | `metadata/genomes.tsv`; NCBI BUSCO versions differ (4.0.2–5.7.1) |

## Environment and verification

- Environments: `environment.yml` (croc_toga2) + `workflows/envs/*.yml`; all solve on osx-arm64 and linux-64
  (dry-run 2026-12-08; AGAT, OMArk, RepeatModeler only as osx-64 builds on the Mac). Lock files: not yet.
- Last checks run: `scripts/install_tools.sh` on macOS arm64, 2026-12-08: OK (TOGA2 and make_lastz_chains tests pass)
- Known limitations or failures: pre-commit, nbstripout and jupyter are not installed locally;
  `git init` was blocked by the agent sandbox (cannot write `.git/hooks`)

## Open questions

Undecided points. Agents flag these; they don't resolve them.

- Sequence names for chains/TOGA2: make_lastz_chains v2.0.9 cannot handle names with dots (all NCBI accessions).
  Plan (technical, step 04): one renamed copy per genome ('.' -> '_'), 2bit v0, with a rename table, used by both
  make_lastz_chains and TOGA2 so names match; results translated back to NCBI names at the end.
- Mock details: which ~10 Mb C. siamensis region (e.g. gene-dense, typical), minimap2 settings and the
  alignment-coverage cut-off for selecting query scaffolds.
- Step 08: check that OMAmer 2.1 reads the May 2026 `LUCA.h5` database.
- Bioconda check (2026-12-08): `ncbi-fcs-gx` is Linux-only; metaeuk has no macOS arm64 build; TOGA2 (built from
  source) is untested on macOS.
- How does TOGA2 handle genes split across scaffolds (query contig N50 99 kb)? No `--fragmented_genome`-like option
  was found in the docs; check `toga2.py run --help` / wiki or ask the authors.
- Reference annotation input: all RefSeq protein-coding isoforms or a reduced set (e.g. one per gene)?
  Affects runtime and the isoform file.
- Masking of the references: the make_lastz_chains README says NCBI masking is "NOT sufficient" and recommends
  RepeatModeler 2 for reference AND query genomes. Re-masking both references adds ~2–5 server days each.
  Options: re-mask all three genomes; re-mask only the query; keep NCBI masking and watch LASTZ run times.
- TOGA2 companion data: TOGA2 can use precomputed intron classes / SpliceAI tracks for genomes in its companion
  dataset (hgdownload.soe.ucsc.edu); check whether rAllMis1 or Csi_T2T_1.0 are included before computing them.
- SpliceAI input for TOGA2 (`--spliceai_dir` or `--no_spliceai`).
- Masking: keep the existing lowercase or re-mask (after the step 01 report).
- FCS-GX hits: which actions to apply (after the step 02 report).
- Does the server have internet access for downloads (NCBI Datasets, BUSCO/OMAmer databases), and is the FCS-GX
  database already there?
- Mock data details: number of scaffolds, selection rule, which reference chromosomes.
- Final figure list (proposal in `docs/project_context.md`).
