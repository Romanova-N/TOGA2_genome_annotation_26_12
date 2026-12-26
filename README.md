# TOGA2 annotation of the Cuban crocodile genome

Protein-coding gene annotation of *Crocodylus rhombifer* (assembly GCA_038503035.1) with TOGA2, and a quality
comparison with crocodilian RefSeq annotations. Three annotations are made:

- **S1**: TOGA2 with the Siamese crocodile (*C. siamensis*, T2T assembly) as reference.
- **S2**: TOGA2 with the American alligator (*A. mississippiensis*) as reference.
- **S3**: S1 and S2 combined into one annotation (`toga2.py integrate`).

Methods in detail: [`docs/methods.md`](docs/methods.md). Current state of the project: [`HANDOFF.md`](HANDOFF.md).

## What the workflow does

One command runs the whole analysis as a Snakemake workflow; every tool runs in an Apptainer container.

| Step | What happens | Main output |
|---|---|---|
| 01 | Assembly statistics and soft-masking of the query and both references | `results/tables/<data>/01_assembly_stats.tsv` |
| 04 | Genomes converted to 2bit; reference annotations prepared for TOGA2 | `data/interim/<data>/04_*` |
| 05 | Genome alignment chains, each reference vs the query | `data/interim/<data>/05_*.chain.gz` |
| 06 | SpliceAI splice sites in the query; one TOGA2 run per reference = S1, S2 (+ two SpliceAI checks) | `data/interim/<data>/06_*_toga2/` |
| 07 | The two TOGA2 runs combined into S3 | `data/interim/<data>/07_S3_integrated/` |
| 08 | Quality: BUSCO, OMArk, TOGA2 gene classes, gene structure, for S1, S2, S3 and 7 RefSeq annotations | `results/tables/<data>/08_annotation_qc.tsv` |
| 10 | Final S1, S2 and S3 files with the query's NCBI sequence names (BED, GTF, UCSC browser files) | `data/processed/<data>/10_*_ncbi_names/` |
| 09 | Summary table and figures (a notebook, run separately) | `results/figures/<data>/09_*` |

`<data>` is `mock` (small test set) or `full`. Two optional steps are not in the default run; add them with a mode
(below): 02, a contamination screen of the query (FCS-GX), and 03, new repeat masking (RepeatModeler + RepeatMasker).

Step 11 is a one-off fix outside the workflow: `scripts/11_patch_utrs.py` adds the UTRs of genes split across
scaffolds (a TOGA2 patch, checked in `notebooks/11_utr_fix.ipynb`) to a TOGA2 run made with the unpatched image, and
keeps the unpatched files. The next workflow run then rebuilds step 10 (server commands:
[`docs/server_run_guide.md`](docs/server_run_guide.md)).

## Before the first run (once per machine)

The workflow runs on Linux with Apptainer: on a Mac inside a Linux VM, on a server with SLURM. Step-by-step setup
for both: [`docs/server_run_guide.md`](docs/server_run_guide.md). In short:

```bash
# 1. Main environment (Snakemake, Nextflow, Python libraries)
mamba env create -f environment.yml
mamba activate croc_toga2

# 2. Paths to the reference files and databases: copy the variable names from config/refs.example.env into
#    ~/refs.env and fill them in (in the Mac VM: export REFS_ENV=<path of that file>)

# 3. Input data: reference genomes, comparison annotations, BUSCO lineage, OMAmer database (~13 GB).
#    Runs in the background; run it again to resume after an interruption.
bash scripts/download_data.sh

# 4. Container images and the make_lastz_chains pipeline, with a test run of each tool
bash scripts/fetch_containers.sh        # server: see docs/server_run_guide.md for the options

# 5. Only for developing the code (once per copy of the repository)
python -m ipykernel install --user --name croc_toga2 --display-name "Python (croc_toga2)"
nbstripout --install
pre-commit install
```

## How to run

Always from the project folder, with the environment active (`mamba activate croc_toga2`).

```bash
bash scripts/run_workflow.sh mock      # test data (Mac VM or server), about 2-3 hours from scratch
bash scripts/run_workflow.sh full      # full data (server only), several days
```

That's all: this runs every step the project uses (01, 04–08, 10) in the right order. Steps that are already done
are not repeated. If a run stops, the same command continues it.

**Before the first mock run**, make the test set once (needs the query assembly, `CRHOM_GENOME_FA` in `refs.env`):

```bash
python scripts/00_make_mock_data.py    # writes data/interim/00_mock/ (~2 min)
```

**On the full data** the command first lists the heavy jobs (SpliceAI, alignment chains, TOGA2) with their
resource needs and asks `Start these heavy jobs? [y/N]`. Run it inside `tmux` or `screen`: it must keep running
while its SLURM jobs run.

### Modes

Add a mode to leave parts out or to add the optional steps. The default is `all`.

| Mode | What changes |
|---|---|
| `all` (default) | steps 01, 04–08 and 10 |
| `no_qc` | leaves out steps 01 and 08 (assembly statistics; BUSCO, OMArk, QC table) |
| `no_ncbi_naming` | leaves out step 10 (final files with NCBI sequence names) |
| `no_spliceai_check` | leaves out the SpliceAI checks: the one before TOGA2 (can TOGA2 read the SpliceAI tracks?) and the count after it (how many splice sites have SpliceAI support) |
| `only_s1` | setting S1 alone (C. siamensis): steps 04–06, 08 and 10 for S1, without the alligator run, S2 and S3; the step 08 table has S1 and the comparisons only (redone with all three by a later run without it) |
| `resume_toga2_alignment` | after a TOGA2 run stopped because some CESAR alignment batches failed: reruns only those batches (TOGA2's own list), keeps the finished ones, and continues TOGA2 from there. Only for a rerun with the same inputs |
| `with_fcs` | adds step 02: FCS-GX contamination screen of the query. Report only, nothing is removed. Needs the FCS-GX database and a server node with 512 GiB RAM, also for the mock data |
| `with_repeat_masking` | adds step 03: RepeatModeler + RepeatMasker for the genomes in `repeat_masking.genomes` (`config/params.yaml`; default: the query). Steps 04–10 then use the new soft-masking. Days on the full data |

```bash
bash scripts/run_workflow.sh full no_qc
bash scripts/run_workflow.sh mock no_qc,no_ncbi_naming          # several modes: join with commas
bash scripts/run_workflow.sh full with_fcs,with_repeat_masking  # both optional steps
```

Decide on the optional steps **before** the main run:

- **Contamination:** check the assembly's contamination report first. For assemblies NCBI screened with FCS-GX,
  the report is on the assembly's FTP page (`*_fcs_report.txt`; for this query: clean). Use `with_fcs` if there is
  no such report or it is outdated.
- **Repeat masking:** run the masking check alone and read its report (`logs/<data>/01_assembly_stats_*_report.md`:
  % soft-masked bases overall and per sequence). Use `with_repeat_masking` only if the masking looks insufficient.

  ```bash
  bash scripts/run_workflow.sh full step01
  ```

Choose `no_spliceai_check` and `with_repeat_masking` before the TOGA2 runs start: changing them later reruns TOGA2
(and, for `with_repeat_masking`, everything from step 04 on).

### Useful options

```bash
bash scripts/run_workflow.sh full -n         # dry run: only list the jobs, run nothing
bash scripts/run_workflow.sh mock step08     # one step only (step01 ... step10), with the steps it needs
```

Anything after the mode is passed on to Snakemake (e.g. `--rerun-triggers mtime`).

### Summary notebook (step 09)

After the workflow: set `DATASET` (`mock` or `full`) in the first cells of `notebooks/09_summary.ipynb`, then

```bash
cd notebooks
jupyter nbconvert --to notebook --execute --inplace 09_summary.ipynb
jupyter nbconvert --to html 09_summary.ipynb
```

## Where to find the results

| What | Where |
|---|---|
| Final annotations with NCBI sequence names (BED, GTF, UCSC browser files) | `data/processed/<data>/10_S1_ncbi_names/`, `10_S2_ncbi_names/`, `10_S3_ncbi_names/` |
| TOGA2 output: proteins, gene tables, everything else | S1: `data/interim/<data>/06_csia_Csi_T2T_1.0_toga2/`; S2: `06_amis_rAllMis1_toga2/`; S3: `07_S3_integrated/` |
| Quality table (all annotations) | `results/tables/<data>/08_annotation_qc.tsv` |
| Summary figures and table | `results/figures/<data>/09_*`, `results/tables/<data>/09_*` |
| A short report per step (what was done, numbers, warnings) | `logs/<data>/NN_*_report.md` |
| Full tool logs | `logs/<data>/NN_*.log` |

## Repository layout

| Folder | Contents | In git |
|---|---|---|
| `workflows/` | Snakemake workflow (`Snakefile`, one rule file per step), profiles, TOGA2 image recipe | Yes |
| `scripts/` | `run_workflow.sh`, setup scripts, the scripts the workflow calls | Yes |
| `src/` | Python functions | Yes |
| `notebooks/` | Summary notebook (step 09) and its HTML export | `.ipynb` only, without outputs |
| `config/` | `params.yaml` (every analysis parameter), `containers.yaml`, `refs.example.env` | Yes |
| `metadata/` | `genomes.tsv`: every genome and its role | Yes |
| `docs/` | Methods, run guide, project context, decision log (`notes.md`) | Yes, except `*.private.*` |
| `data/` | `raw/` (downloads, read-only), `interim/`, `processed/`; registry in `data/README.md` | Only the README |
| `results/`, `logs/` | Tables and figures; logs and reports | No |
| `tools/` | Container images and pipeline code (made by `scripts/fetch_containers.sh`) | No |

All files of one step share the prefix `NN_`. Rules for people and AI agents: `AGENTS.md`, `RULES.md`.
