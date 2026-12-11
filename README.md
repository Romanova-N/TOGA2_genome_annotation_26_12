# TOGA2 annotation of the Cuban crocodile genome

> Protein-coding gene annotation of *Crocodylus rhombifer* (GCA_038503035.1) with TOGA2, using the *C. siamensis* T2T
> reference alone or integrated with *Alligator mississippiensis*, and a quality comparison with crocodilian RefSeq annotations.

## Status

See `HANDOFF.md` for the current state and next step.

## Setup

Tools run in Apptainer containers (`config/containers.yaml`); the workflow runs on Linux: on the Mac inside a Lima
VM, on the server with SLURM. Step-by-step for both machines: `docs/server_run_guide.md`.

```bash
# 1. main environment (Snakemake, Nextflow, Python libraries): mamba env create -f environment.yml
# 2. reference variables in ~/refs.env (see config/refs.example.env; in the Mac VM point REFS_ENV to it)
# 3. container images + make_lastz_chains pipeline, with the tools' test runs (writes logs/fetch_containers_*):
bash scripts/fetch_containers.sh                 # server: --format sandbox --toga2-sif <toga2.sif>
# 4. input data: reference genomes, comparison annotations, BUSCO lineage, OMAmer database (~13 GB).
#    Runs in the background; rerun to resume after an interruption (writes logs/download_data_*):
bash scripts/download_data.sh
# 5. once per copy of the repository:
mamba activate croc_toga2
python -m ipykernel install --user --name croc_toga2 --display-name "Python (croc_toga2)"
nbstripout --install
pre-commit install
```

## How to run

Steps 00–09 are listed in `HANDOFF.md`. Steps 01–08 run through the Snakemake workflow in `workflows/`; the summary
step is a notebook in `notebooks/`. The Mac VM runs the small mock dataset (all tools except FCS-GX).

```bash
mamba activate croc_toga2
# step 00: mock dataset in data/interim/00_mock/ (~2 min, ~7 GB RAM; needs CRHOM_GENOME_FA in ~/refs.env)
python scripts/00_make_mock_data.py
# workflow steps: targets step01 ... step08 and step10 (NCBI sequence names in the final files); local profile in the Mac VM,
# slurm profile on the server. The wrapper lists the heavy jobs (FCS-GX, repeat masking, SpliceAI, chains, TOGA2)
# and asks y/N before a full-data run; it refuses full data without SLURM. -n = dry run.
bash scripts/run_workflow.sh step10 mock step06 step08
bash scripts/run_workflow.sh step08 full -n     # server only
# step 09: summary table and figures (results/tables|figures/<dataset>/09_*); set DATASET in the first cells
cd notebooks && jupyter nbconvert --to notebook --execute --inplace 09_summary.ipynb \
    && jupyter nbconvert --to html 09_summary.ipynb
```

## Layout

| Folder | Contents | In git |
|---|---|---|
| `notebooks/` | Analysis notebooks `NN_name.ipynb` (Python or R) and their `.html` exports | `.ipynb` only, without outputs |
| `src/`, `R/` | Python and R functions: `common`, `nbNN_name`, `plotting` | Yes |
| `scripts/` | Command-line scripts and SLURM jobs | Yes |
| `workflows/` | Snakemake workflow, profiles, TOGA2 image recipe (`containers/`) | Yes |
| `tools/` | Container images, make_lastz_chains pipeline code (made by `scripts/fetch_containers.sh`) | No |
| `config/` | Parameters and required reference variables | Yes |
| `metadata/` | Sample sheet and data dictionary | Depends on data policy |
| `data/` | `raw/` (read-only), `interim/`, `processed/`; registry in `data/README.md` | Only README |
| `results/` | `figures/`, `tables/` | No |
| `logs/` | Script logs and reports | No |
| `docs/` | Project context, decision log | Yes, except `*.private.*` |

All files from one analysis step share the prefix `NN_`. Rules for people and AI agents: `AGENTS.md`, `RULES.md`.
