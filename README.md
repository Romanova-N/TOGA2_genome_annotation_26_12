# TOGA2 annotation of the Cuban crocodile genome

> Protein-coding gene annotation of *Crocodylus rhombifer* (GCA_038503035.1) with TOGA2, using the *C. siamensis* T2T
> reference alone or integrated with *Alligator mississippiensis*, and a quality comparison with crocodilian RefSeq annotations.

## Status

See `HANDOFF.md` for the current state and next step.

## Setup

```bash
# 1. add TOGA2_DIR and MAKE_LASTZ_CHAINS_DIR to ~/refs.env (see config/refs.example.env)
# 2. environments + TOGA2 + make_lastz_chains, with their test runs (writes logs/install_tools_*):
bash scripts/install_tools.sh
# 3. input data: reference genomes, comparison annotations, BUSCO lineage, OMAmer database (~13 GB).
#    Needs BUSCO_DOWNLOADS_DIR and OMAMER_DB in ~/refs.env. Runs in the background and survives closing the
#    terminal / SSH session; rerun to resume after an interruption (writes logs/download_data_*):
bash scripts/download_data.sh
# 4. once per copy of the repository:
mamba activate croc_toga2
python -m ipykernel install --user --name croc_toga2 --display-name "Python (croc_toga2)"
nbstripout --install
pre-commit install
```

Reference files are read from `~/refs.env` (one per machine). The variables this project needs are listed in
`config/refs.example.env`.

## How to run

Steps 00–09 are listed in `HANDOFF.md`. Heavy steps run through the Snakemake workflow in `workflows/` on the
server (SLURM, conda); the summary step is a notebook in `notebooks/`.
On a laptop, `data/` holds only a small mock subset, and the workflow is only dry-run there.

## Layout

| Folder | Contents | In git |
|---|---|---|
| `notebooks/` | Analysis notebooks `NN_name.ipynb` (Python or R) and their `.html` exports | `.ipynb` only, without outputs |
| `src/`, `R/` | Python and R functions: `common`, `nbNN_name`, `plotting` | Yes |
| `scripts/` | Command-line scripts and SLURM jobs | Yes |
| `workflows/` | Workflow definitions (e.g. Snakemake) | Yes |
| `config/` | Parameters and required reference variables | Yes |
| `metadata/` | Sample sheet and data dictionary | Depends on data policy |
| `data/` | `raw/` (read-only), `interim/`, `processed/`; registry in `data/README.md` | Only README |
| `results/` | `figures/`, `tables/` | No |
| `logs/` | Script logs and reports | No |
| `docs/` | Project context, decision log | Yes, except `*.private.*` |

All files from one analysis step share the prefix `NN_`. Rules for people and AI agents: `AGENTS.md`, `RULES.md`.
