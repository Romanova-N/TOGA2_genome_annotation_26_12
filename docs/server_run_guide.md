# Running the workflow: Mac VM (mock data) and server

For the project owner. Every tool of steps 02–08 runs in an Apptainer container (`config/containers.yaml`).
The Mac runs the workflow inside a Linux VM; the server runs it with SLURM. Status of each check:
`HANDOFF.md` ("Environment and verification").

## 1. Mac: Lima VM

One-time VM (Ubuntu arm64 with Apptainer; amd64 images run through Rosetta). It mounts only three folders, at the
same paths as on the Mac: the project folder (writable), `~/Server/ref_sequences` and `~/Server/databases`
(read-only); it does not see the rest of the Mac home (e.g. `~/.ssh`).

```bash
limactl create --name=apptainer --cpus=10 --memory=24 --disk=100 --vm-type=vz --rosetta \
    --mount-only <project folder>:w --mount-only <Mac home>/Server/ref_sequences \
    --mount-only <Mac home>/Server/databases template:apptainer
limactl start apptainer
```

`refs.env` is `~/Server/ref_sequences/refs.env` (`~/refs.env` on the Mac links to it) and uses full paths only,
because the VM's home folder (`/home/<user>.linux`) differs from the Mac's. That home holds Miniforge,
`~/.etetoolkit` (OMArk taxonomy) and Apptainer's cache.

```bash
limactl shell apptainer                      # all commands below run inside the VM
# once: Miniforge (Linux arm64) in the VM home, then the main environment
curl -L -o miniforge.sh https://github.com/conda-forge/miniforge/releases/latest/download/Miniforge3-Linux-aarch64.sh
bash miniforge.sh -b -p ~/miniforge3 && ~/miniforge3/bin/mamba shell init -s bash && exec bash
cd <project folder> && mamba env create -f environment.yml
# every session
mamba activate croc_toga2
export REFS_ENV=<Mac home>/Server/ref_sequences/refs.env
bash scripts/fetch_containers.sh             # once: images as .sif, builds TOGA2, runs the tools' test data
bash scripts/run_workflow.sh mock          # mock run: all steps used (01, 04-08, 10); modes in README.md
```

From a Mac terminal without entering the VM (`.bashrc` is not read then, so give both settings explicitly):
`limactl shell apptainer env REFS_ENV=<Mac home>/Server/ref_sequences/refs.env bash -c
'export PATH=$HOME/miniforge3/envs/croc_toga2/bin:$PATH; cd <project folder> && bash scripts/run_workflow.sh ...'`

The VM budget is 10 CPUs / 24 GB (`config/params.yaml`, `resources.local`). Full data is refused in the VM.

## 2. Server: one-time setup

The server (since 2026-12-26) has Apptainer built in (no module), internet on the login nodes, and a small home
folder (30 GiB, 500,000 files): put Miniforge, the databases and the images on the project storage. Site details
(paths, account): `docs/compute_resources.private.md`.

```bash
cd <project storage>/<personal folder>
git clone <repository> && cd TOGA2_genome_annotation_26_12_containers
# once: Miniforge on the project storage, then the main environment
curl -L -o miniforge.sh https://github.com/conda-forge/miniforge/releases/latest/download/Miniforge3-Linux-x86_64.sh
bash miniforge.sh -b -p <project storage>/<personal folder>/miniforge3
<project storage>/<personal folder>/miniforge3/bin/mamba shell init -s bash && exec bash
mamba env create -f environment.yml && mamba activate croc_toga2
# ~/refs.env (see config/refs.example.env): CRHOM_GENOME_FA, BUSCO_DOWNLOADS_DIR, OMAMER_DB, FCS_GX_DB_DIR,
# CONTAINER_IMAGES_DIR (on the project storage, ~15 GB), SLURM_ACCOUNT
bash scripts/download_data.sh                # references, comparison annotations, BUSCO lineage, LUCA.h5
# images: SIF files; the TOGA2 image is the toga2.sif built in the Mac VM (copied here), not rebuilt
bash scripts/fetch_containers.sh --toga2-sif <copied toga2.sif>
```

On a server that cannot run SIF files (the previous one): `--format sandbox --toga2-sif <copied toga2.sif>`.

Also needed once:

- **FCS-GX database** (~470 GiB; only for mode `with_fcs`, step 02), with the download program in the FCS-GX image (**untested**):
  `apptainer exec --bind "$FCS_GX_DB_DIR" <images>/fcs_gx sync_files.py get --mft
  https://ftp.ncbi.nlm.nih.gov/genomes/TOOLS/FCS/database/latest/all.manifest --dir "$FCS_GX_DB_DIR"`.
  Rerunning resumes and checks the files.
- **NCBI taxonomy for OMArk**: rule `omark_taxonomy` downloads it once (needs internet where it runs). If compute
  nodes have no internet, run the mock step 08 first from a node that has it.
- **SLURM settings**: partitions in `config/params.yaml` (`server`, `chains.partition_mock` / `partition_full`)
  and `workflows/profiles/slurm/config.yaml`; the account comes from `SLURM_ACCOUNT` in `~/refs.env`.

### Moving to a new server: saved results

Results saved on the previous server (tar files, the S1 chain file and `sha256.txt`; what was saved:
`docs/notes.md` 2026-12-26) are restored into a fresh clone, after `~/refs.env` is set and before
`scripts/download_data.sh` (which then skips the restored downloads):

```bash
bash scripts/restore_saved_results.sh <folder with the saved files>
```

It unpacks with the original file dates and without Snakemake's records (`.snakemake/metadata`), so Snakemake
decides by file dates alone and reruns nothing that was finished; it rebuilds TOGA2's Nextflow settings for this
server and points TOGA2's S1 job files to the new folder (report in `logs/restore_saved_results_*_report.md`).
TOGA2's binary `exon_storage.hdf5` files (read by every CESAR alignment job) keep the old path; the report then asks
for `PREVIOUS_PROJECT_DIR=<old project path>` in `~/refs.env`, and the containers see this folder at that path too.
Without it every resumed alignment batch fails at once (CESAR: "Cannot open file" for a profile; 2026-12-26). It is
not needed once the S1 run has finished (TOGA2 then removes its `tmp` folder).

## 3. Mock run on the server first

Checks the setup end to end in a few hours. Run inside `tmux` on a login node: Snakemake must keep running while
the SLURM jobs run.

```bash
tmux new -s croc
mamba activate croc_toga2
bash scripts/run_workflow.sh mock
```

The optional steps 02 (FCS-GX) and 03 (repeat masking) are not part of the default run; add them with the modes
`with_fcs` / `with_repeat_masking` (README.md). This project does not use them: NCBI's FCS-GX screen of the query
is clean, and the existing soft-masking is kept.

## 4. Full run

```bash
bash scripts/run_workflow.sh full           # all steps used (01, 04-08, 10); modes in README.md
```

The command first prints the jobs it would run. If heavy jobs are among them, it lists them and asks
`Start these heavy jobs? [y/N]`; anything but `y` stops. Without a terminal (e.g. inside `sbatch`) it never
starts them. To check results in between, the steps can also be run one at a time, in this order (each command
also runs the earlier steps it needs):

| Order | Command | Heavy jobs (asks first) | Rough need (full data) |
|---|---|---|---|
| 1 | `bash scripts/run_workflow.sh full step01` | – | minutes |
| 2 | `bash scripts/run_workflow.sh full step05` | LASTZ chains ×2 | one whole-node job per reference, attempts of up to 72 h; 1–4 days |
| 3 | `bash scripts/run_workflow.sh full step06` | SpliceAI, TOGA2 run ×2 | one whole-node job each; ≤ 24 h each |
| 4 | `bash scripts/run_workflow.sh full step07` | – | < 1 h |
| 5 | `bash scripts/run_workflow.sh full step08` | – | hours (BUSCO genome mode longest) |
| 6 | `bash scripts/run_workflow.sh full step10` | – | minutes |

Step 06 checks SpliceAI twice: before the TOGA2 runs it reads the SpliceAI tracks the way TOGA2 does and **stops**
if TOGA2 could not read them (`logs/full/06_check_spliceai_tracks_*_report.md`); after each run it counts the splice
sites with SpliceAI support (`results/tables/full/06_*_spliceai_support.tsv`; 0 = SpliceAI not used).

Step 04 runs automatically as part of step 05. Mode `no_spliceai_check` skips both checks (decide before the
TOGA2 runs).

### Interruptions

Rerun the same command. make_lastz_chains continues where it stopped (Nextflow `-resume`); other interrupted jobs
start again from their beginning. A chain job that reaches its time limit (`chains.runtime_h_full`) is resubmitted
by Snakemake itself (`chains.retries_full`) and continues the same way. TOGA2 runs that stopped because some
alignment batches failed: mode `resume_toga2_alignment` reruns only those batches (README.md).

### Step 11: UTR patch of a finished TOGA2 run

For a TOGA2 run made with the unpatched image (S1, 2026-12-26). TOGA2 deletes its `tmp/` folder at the end, so it
cannot resume from its last step; `scripts/11_patch_utrs.py` reruns TOGA2's own UTR step (patched) and GTF conversion
on the run's final files instead. It first keeps the unpatched files (`data/interim/full/11_S1_unpatched/`) and
reproduces TOGA2's files with the original programs; it replaces the BED with UTRs and the GTF only if every check
passes, and moves step 10's folder of the setting aside. The UCSC BigBed files keep the unpatched UTRs.

1. The patched UTR program, built in the Mac VM (`scripts/11_build_utr_projector.sh`), copied to the same path:
   `data/interim/mock/11_utr_fix/utr_projector_patched` (check its sha256 against the Mac copy).
2. A small SLURM job (partition `server.partition_node`, account from `refs.env`), with `croc_toga2` active:
   ```bash
   sbatch -A <account> -p <partition> -c 4 --mem 250G -t 6:00:00 -J utr_patch \
       --wrap "python scripts/11_patch_utrs.py --dataset full --setting S1 --reference csia_Csi_T2T_1.0"
   ```
3. Report: `logs/full/11_patch_utrs_S1_*_report.md` (status OK = applied); tables
   `results/tables/full/11_S1_utr_patch_checks.tsv` and `11_S1_split_pieces.tsv`.
4. The next workflow run (e.g. `full only_s1`) rebuilds step 10 from the patched files; its job list must not
   contain `toga2_run`.

### Where results appear

- Reports for each step: `logs/full/NN_*_report.md`; tool logs: `logs/full/NN_*.log`
- TOGA2 settings: S1 = `data/interim/full/06_csia_Csi_T2T_1.0_toga2/`, S2 = `data/interim/full/06_amis_rAllMis1_toga2/`,
  S3 = `data/interim/full/07_S3_integrated/`
- QC table: `results/tables/full/08_annotation_qc.tsv`; summary notebook: `notebooks/09_summary.ipynb`
- Final annotation files with NCBI sequence names (step 10): `data/processed/full/10_S1_ncbi_names/`,
  `10_S2_ncbi_names/`, `10_S3_ncbi_names/` (BED, GTF, pseudogenes, inactivating mutations; proteins and gene tables
  stay in the TOGA2 folders above, they contain no sequence names)

## 5. Resources Snakemake requests per job (SLURM)

From the rules (`threads`, `mem_mb`, `runtime`, `slurm_partition`). make_lastz_chains, TOGA2 and SpliceAI run
their tasks inside their one job (Nextflow's local executor); chain tasks ask 1–16 CPUs, 24–80 GB, capped by
`chains.task_limits_full`.

| Rule | CPUs | Memory | Time limit (full) | Partition |
|---|---|---|---|---|
| fcs_gx | 48 | 512 GiB | 8 h | `server.partition_memory` |
| toga2_spliceai, toga2_run | 256 (`toga2.threads_full`) | 700 GB (`toga2.mem_gb_full`) | 24 h | `server.partition_node` |
| make_lastz_chains (one job per reference) | 256 (`chains.threads_full`) | 700 GB (`chains.mem_gb_full`) | 72 h per attempt, up to 4 attempts | `chains.partition_full` |
| toga2_prepare_input | 8 | 64 GB (mock 8 GB) | 4 h | profile default |
| busco_proteins / busco_genome | 8 | 32 / 96 GB (mock 8 / 16 GB) | 12 h / 24 h | profile default |
| omark | 8 | 20 GB | 12 h | profile default |
| others | 1 | 4–8 GB | 2 h | profile default |

BUSCO protein mode was killed at 8 GB on the full proteomes; genome mode's memory is not measured. `busco_genome`
asks for 24 h, so that it fits the account's CPU-minute limit even if the server counts memory as CPUs.

TOGA2 aligns its CESAR memory classes at the same time, one Nextflow each: `toga2.alignment_class_mem_gb_full` gives
each class its share of the job's memory, so that together they fit the node.

Some accounts limit the sum of CPUs x requested minutes of all running jobs (SLURM `GrpTRESRunMins`; check with
`sacctmgr show assoc where account=<account> format=Account,User,GrpTRESRunMins%45`). The previous server had such
a limit (7-day chain jobs never started, 2026-12-12), hence the short chain attempts used there. The current
server's account has one too, lower still (one 256-CPU node fits for less than 4 h; a job over the limit waits with
`AssocGrpCPURunMinutesLimit` forever): the S1 resume therefore runs as a smaller job (`toga2.resume_threads_full`,
`resume_mem_gb_full`: 40 CPUs, 250 GB, 24 h), as only the 40 failed alignment batches rerun, on 1 CPU each.

## 6. Untested

- Everything on the current server (SLURM profile, SIF images, partitions, account, restore script on real data).
- FCS-GX itself and its database download (Linux-only, needs the database).
- The `y` answer of `scripts/run_workflow.sh` (the agent's sandbox has no terminal).
