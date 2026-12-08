# Project handoff

Current state of the project, so the next session (agent or person) can continue without reading old chats.
Keep it short and current: rewrite sections instead of appending. The dated history goes in `docs/notes.md`.
State facts that can be verified, and link the notebook, script or report that supports them.
This file is in git: no unpublished results in detail, no sample-level details, no private paths or credentials.
Sensitive details go in `docs/project_context.private.md`.

## Current state

Context files filled in (2026-12-08): `docs/project_context.md`, `data/README.md`, `metadata/README.md`,
`metadata/genomes.tsv`, `config/refs.example.env`, `config/params.yaml` (skeleton). No code and no analysis yet.
Not a git repository yet (to be initialised by the project owner). No `environment.yml` yet.

## Next step

Agree on the software list for `environment.yml`
(local project env; same file used to create the server env) and write `src/paths.py`, step 00 (mock dataset
script) and a Snakemake skeleton in `workflows/`.
Local mock run estimate and server resource recommendations: `docs/resources.md` (to be updated with measured times).

## Analysis steps

Mock runs locally (all tools that install on macOS; FCS-GX only on the server), then mock + full runs on the server (SLURM, conda, no containers), all via Snakemake.

| Step | Notebook / script | Status | Last run (data) | Notes |
|---|---|---|---|---|
| 00 | `scripts/00_make_mock_data.*` | planned | – | matched regions: C. siamensis region → query scaffolds (minimap2) → alligator region (shared gene symbols) |
| 01 | `workflows/` rule `01_assembly_stats_masking` | planned | – | contiguity stats, % lowercase overall/per scaffold |
| 02 | `workflows/` rule `02_fcs_gx` | planned | – | report only; cleaning after owner review |
| 03 | `workflows/` rule `03_repeat_masking` | planned, conditional | – | RepeatModeler + RepeatMasker, only if 01 shows it is needed |
| 04 | `workflows/` rule `04_prepare_references` | planned | – | download, `toga2.py prepare-input`, 2bit |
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
| 2026-12-08 | 02 | FCS-GX only (FCS-adaptor is container-only); hits reviewed by owner before removal | no containers on server |
| 2026-12-08 | 01/03 | Assembly already contains lowercase; keep or re-mask decided after the step 01 report, no fixed threshold | masking origin unknown |
| 2026-12-08 | 08 | Metrics: BUSCO proteins (`sauropsida_odb10`), OMArk, TOGA2 classes + gene stats, assembly BUSCO | odb10 = lineage NCBI reports |
| 2026-12-08 | 08–09 | Comparison set = the 7 NCBI RefSeq crocodilian annotations; BUSCO/OMArk recomputed uniformly, NCBI-reported values kept as an extra column | `metadata/genomes.tsv`; NCBI BUSCO versions differ (4.0.2–5.7.1) |

## Environment and verification

- Environment: `environment.yml` not yet written; lock file for result runs: not yet
- Last checks run: none (no code yet)
- Known limitations or failures: pre-commit, nbstripout and jupyter are not installed locally;
  `git init` was blocked by the agent sandbox (cannot write `.git/hooks`)

## Open questions

Undecided points. Agents flag these; they don't resolve them.

- Mock details: which ~10 Mb C. siamensis region (e.g. gene-dense, typical), minimap2 settings and the
  alignment-coverage cut-off for selecting query scaffolds.
- OMAmer database (LUCA.h5): size and RAM not documented; may not fit the 24 GB local budget.
- Bioconda check (2026-12-08): `ncbi-fcs-gx` is Linux-only; metaeuk has no macOS arm64 build; TOGA2 (built from
  source) is untested on macOS.
- How does TOGA2 handle genes split across scaffolds (query contig N50 99 kb)? No `--fragmented_genome`-like option
  was found in the docs; check `toga2.py run --help` / wiki or ask the authors.
- Reference annotation input: all RefSeq protein-coding isoforms or a reduced set (e.g. one per gene)?
  Affects runtime and the isoform file.
- TOGA2 version to pin (latest seen: v2.0.12) and how it is installed (conda env from `assets/venv/conda.yaml`).
- SpliceAI input for TOGA2 (`--spliceai_dir` or `--no_spliceai`).
- Masking: keep the existing lowercase or re-mask (after the step 01 report).
- FCS-GX hits: which actions to apply (after the step 02 report).
- Does the server have internet access for downloads (NCBI Datasets, BUSCO/OMAmer databases), and is the FCS-GX
  database already there?
- Mock data details: number of scaffolds, selection rule, which reference chromosomes.
- Final figure list (proposal in `docs/project_context.md`).
