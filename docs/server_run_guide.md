# Running the workflow on the server

For the project owner, after the server migration. Everything below was tested on the Mac with the mock data,
except what is marked **untested** (SLURM, FCS-GX, Linux). Measured mock times are in `docs/resources.md`.

## 1. One-time setup

```bash
git clone <repository> && cd TOGA2_genome_annotation_26_12
# ~/refs.env (see config/refs.example.env): CRHOM_GENOME_FA, BUSCO_DOWNLOADS_DIR, OMAMER_DB, FCS_GX_DB_DIR,
# TOGA2_DIR, MAKE_LASTZ_CHAINS_DIR
bash scripts/install_tools.sh                # environments croc_toga2, croc_toga2_tool, croc_lastz_chains;
                                             # TOGA2 v2.0.12, make_lastz_chains v2.0.9 + their test runs
                                             # and two patches (make_lastz_chains masking, CESAR path length).
                                             # Installed before 2026-12-09? Run it again: it skips the clones
                                             # and applies the patches.
bash scripts/download_data.sh                # references, comparison annotations, BUSCO lineage, LUCA.h5
mamba activate croc_toga2
```

Also needed once:

- **FCS-GX database** (~470 GiB; only for step 02). Download it into `$FCS_GX_DB_DIR` with the tool's own
  download program, which ships with the FCS-GX environment that Snakemake builds:
  ```bash
  snakemake -s workflows/Snakefile step02 --conda-create-envs-only --config dataset=mock
  # then, with that environment's bin/ on PATH (folder name in .snakemake/conda/, the one with run_gx.py):
  sync_files.py get --mft https://ftp.ncbi.nlm.nih.gov/genomes/TOOLS/FCS/database/latest/all.manifest --dir "$FCS_GX_DB_DIR"
  ```
  Rerunning the same command resumes and checks the files. FCS-GX reads the database fastest from `/dev/shm` or
  local disk on the big-memory node (FCS-GX docs).
- **NCBI taxonomy for OMArk**: on its first run OMArk (through the ete3 library) downloads the current NCBI
  taxonomy dump into `~/.etetoolkit/` (needs internet once, ~1 min). If compute nodes have no internet, run the
  mock step 08 once on a node that has it (or the login node) before the full run.
- **SLURM settings**: in `workflows/profiles/slurm/config.yaml` set `slurm_partition` / `slurm_account` if your
  cluster needs them. In `config/params.yaml` set `chains.cluster_queue` and `toga2.cluster_queue` to the
  partition for the many small jobs that make_lastz_chains and TOGA2 submit themselves (TOGA2's default `batch`
  probably does not exist on the new server). `executor: auto` already means slurm on Linux.

## 2. Mock run on the server first

Checks the installation end to end in ~2–3 h (Mac timings in `docs/resources.md`). Run inside `tmux` or `screen`:
Snakemake must keep running while its SLURM jobs run.

```bash
tmux new -s croc
bash scripts/run_workflow.sh step08 mock     # steps 04-08 (01 too if asked), no questions for mock data
bash scripts/run_workflow.sh step02 mock     # FCS-GX on the mock query: tests the database and big-memory node
```

## 3. Full run

Every command first prints the jobs it would run. If heavy jobs are among them, it lists them with rough
resource needs and asks `Start these heavy jobs? [y/N]`; anything but `y` stops. Without a terminal
(e.g. inside `sbatch`) it never starts them.

| Order | Command | Heavy jobs (asks first) | Rough need (full data) |
|---|---|---|---|
| 1 | `bash scripts/run_workflow.sh step01 full` | – | minutes |
| 2 | `bash scripts/run_workflow.sh step02 full` | FCS-GX | 48 CPUs, 512 GiB node, ≤ 1 h |
| – | **owner reviews** `logs/full/02_fcs_gx_summary_*_report.md` and decides on cleaning | | |
| 3 | `bash scripts/run_workflow.sh step05 full` | LASTZ chains ×2 | thousands of SLURM jobs; days |
| 4 | `bash scripts/run_workflow.sh step06 full` | SpliceAI, TOGA2 run ×2 | hundreds of SLURM jobs; days |
| 5 | `bash scripts/run_workflow.sh step07 full` | – | < 1 h |
| 6 | `bash scripts/run_workflow.sh step08 full` | – | hours (BUSCO genome mode longest) |

Step 04 runs automatically as part of step 05. Step 03 (repeat masking) is not run on the full data (decision
2026-12-08); its code would ask first as well.

**If FCS-GX finds contamination that you decide to remove**, the later steps must use the cleaned assembly: tell
the agent which actions to apply; a cleaning rule is not written yet (open question).

### Interruptions

Rerun the same command: Snakemake starts unfinished jobs again (`rerun-incomplete` in the profile). A long
job that was interrupted starts from its beginning (make_lastz_chains, TOGA2 and RepeatModeler have their own
resume options, not automated here; ask the agent if a multi-day job breaks near its end).

### Where results appear

- Reports for each step: `logs/full/NN_*_report.md`; tool logs: `logs/full/NN_*.log`
- TOGA2 settings: S1 = `data/interim/full/06_csia_Csi_T2T_1.0_toga2/`, S2 = `data/interim/full/07_S2_integrated/`
- QC table: `results/tables/full/08_annotation_qc.tsv`; summary notebook: `notebooks/09_summary.ipynb`

## 4. Resources Snakemake requests per job (SLURM)

From the rules (`threads`, `mem_mb`, `runtime`); the jobs that make_lastz_chains and TOGA2 submit themselves get
their resources from those tools (TOGA2: 3–15 GB per CESAR job by memory class; chains: 16 GB for chaining).

| Rule | CPUs | Memory | Time limit (full) |
|---|---|---|---|
| fcs_gx | 48 | 512 GiB | 8 h |
| prepare_query_genome / prepare_reference_genome | 1 | 8 GB | 2 h |
| toga2_prepare_input | 8 | 8 GB | 4 h |
| make_lastz_chains (head job; submits its own jobs) | 2 | 20 GB | 10 days |
| toga2_spliceai (head job; submits its own jobs) | 8 | 8 GB | 5 days |
| toga2_run (head job; submits its own jobs) | 4 | 16 GB | 7 days |
| toga2_integrate | 1 | 8 GB | 1 day |
| busco_proteins | 8 | 8 GB | 12 h |
| busco_genome | 8 | 16 GB | 3 days |
| omark | 8 | 20 GB | 12 h |
| others | 1 | 4 GB | 2 h |

## 5. Untested (could not be tested on the Mac)

- The SLURM profile and the SLURM executor of make_lastz_chains / TOGA2 Nextflow jobs.
- FCS-GX itself (Linux only); only the summary script was tested, on a hand-made example report.
- The `y` answer of `scripts/run_workflow.sh` (the agent's sandbox has no terminal); the refusal paths are tested.
- Linux builds of all environments (they solve on linux-64; only `install_tools.sh` checks them by running).
