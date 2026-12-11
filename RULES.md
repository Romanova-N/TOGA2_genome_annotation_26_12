# Research and coding rules

Detailed standards for agents and people working in this repository.
If a rule needs a project-specific exception, record the exception and the reason here.

## 1. Explanations: short and consistent

IMPORTANT: Several rules below ask for explanations (methods, choices, caveats). Keep every one of them as short
as possible: usually one sentence, never more than a short paragraph. Notebooks and reports must stay easy to scan.
- Explain only what is not obvious from the code or the heading
- Use the same structure and wording style in every notebook and report
- Say a thing once, in the place where it belongs
- Write questions and proposals for me so they stand on their own, for someone who was not in the session:
  what the choice is, why it matters, the options and their effect, and a recommendation.
  Explain every tool or term on first use.

## 2. Python or R

- Use whichever language has the established, better-validated implementation of a method.
  Default to Python (scverse), but check whether common practice prefers R for the task
  (e.g. some Seurat functionality, Bioconductor packages, pseudobulk differential expression with DESeq2/edgeR).
- When choosing, state in one sentence why this language/package was chosen over the alternative
- One notebook = one language. Move data between languages only at notebook boundaries (see section 7).

## 3. Repository layout

- `notebooks/`  analysis notebooks (Python or R), numbered in run order, each with an `.html` export next to it
- `src/`        Python functions (section 11)
- `R/`          R functions (section 11)
- `scripts/`    command-line scripts and SLURM job files, numbered like notebooks
- `workflows/`  workflow definitions (e.g. Snakemake) for heavy, fixed, repeated steps
- `config/`     `params.yaml` (analysis parameters), `refs.example.env` (required reference variables)
- `metadata/`   sample sheet and data dictionary (section 6)
- `data/`       `raw/` (read-only), `interim/`, `processed/` — not in git; registry in `data/README.md`
- `results/`    `figures/`, `tables/` — not in git
- `logs/`       script logs and reports — not in git
- `docs/`       project context, `methods.md` (section 9) and `notes.md` (dated decision log)
- `HANDOFF.md`  current state and next step
- `README.md`   a user manual, in this order: what the project does, one-time setup, the one command that runs it,
  its options, where the results are, the layout. Internals belong in code comments and `docs/`.

## 4. File naming: analysis prefix

IMPORTANT: Every analysis step has a two-digit number `NN`. Every file produced by or belonging to that step
starts with the same prefix `NN_`, so it is always clear which analysis a file comes from.

| What | Example for step 02 |
|---|---|
| Notebook + HTML export | `notebooks/02_orthologs.ipynb`, `notebooks/02_orthologs.html` |
| Step-specific functions | `src/nb02_orthologs.py` or `R/nb02_orthologs.R` |
| Script (non-notebook step) | `scripts/02_run_orthofinder.sh` |
| Intermediate / processed data | `data/interim/02_ortholog_table.tsv`, `data/processed/02_integrated.h5ad` |
| Figures | `results/figures/02_umap_species.png`, `.pdf` |
| Tables | `results/tables/02_ortholog_counts.tsv` |
| Logs (scripts only) | `logs/02_run_orthofinder_2026-11-09_1430.log`, `..._report.md` |

- After the prefix, use a short descriptive name in lowercase with underscores
- An output belongs to the step that creates it, even if a later step reads it
- New steps get the next free number; ask before renumbering existing steps

## 5. Scientific integrity

IMPORTANT:
- Never invent, estimate or "fill in" results, numbers, gene names, annotations, sample information or citations.
  If something is unknown, say so.
- Never adjust parameters, filters or methods to make a result look better or match the hypothesis.
  If a result contradicts the hypothesis, report it as it is.
- Results on the local test subset are for checking that code runs. Do not interpret them biologically.

Also:
- Separate exploratory observations from formally tested claims, and label which is which
- State assumptions explicitly (e.g. "assuming 1:1 orthologs only")
- Choices that affect conclusions are mine: QC thresholds, normalization, integration method,
  clustering resolution, cell type annotation, statistical tests. Propose options with trade-offs.
- When proposing a threshold, filter or other choice, show what each option does to the real data
  (e.g. counts kept and removed), not only in words
- If my stated reason or expectation for a choice does not hold, say so and give the correct one before acting
- Items under "Open questions" in `HANDOFF.md` are undecided: flag them, don't resolve them

## 6. Data and metadata

- `data/raw/` is immutable. Fix a derived file by changing the code that generates it and rerunning it.
- Every dataset is listed in `data/README.md` with source/accession, version or date, location and checksum
- Sample information comes only from the sample sheet in `metadata/` (documented in `metadata/README.md`).
  Never infer a sample's meaning (condition, time point, species, replicate) from its identifier or file name.
- Do not silently subsample or drop cells, genes, samples or metadata columns; log what was removed, how many, and why
- Refer to compute resources generically ("the server", "the cluster") in files tracked by git. Site-specific names
  (institutions, clusters, partitions, accounts, paths) go only in `*.private.*` files or `refs.env`.
- Never write sample-level details or unpublished results into files tracked by git unless I approved it.
  Sensitive notes go in `*.private.*` files, which are not in git.

## 7. Single-cell data conventions

AnnData (Python):
- Raw counts are always kept in `adata.layers["counts"]`; never overwrite them
- Say which matrix is in `adata.X` (counts / normalized / log1p) in a markdown cell whenever it changes

Seurat (R):
- Keep raw counts in the `counts` layer of the RNA assay; never overwrite them
- State the Seurat version and which assay/layer is used at each step

Both:
- Gene identifiers: <!-- e.g. Ensembl IDs as feature names, symbols in a separate column -->
- Cross-species objects: <!-- e.g. species prefix in feature names; which ortholog table is used; 1:1 only or not -->
- Sample metadata columns: <!-- e.g. sample_id, species, condition, timepoint, replicate, batch -->

Converting between AnnData and Seurat:
- Use one documented conversion route for the whole project: <!-- e.g. .h5ad read in R with zellkonverter / anndataR -->
- After every conversion, check and print that cells, genes, metadata columns and total raw counts are unchanged

## 8. Statistics

Every statistical analysis follows this order:

1. **Descriptive part first.** Before any test or model, show the basic properties of the data:
   n per group (cells and samples), distributions (histograms / violin plots), summary statistics
   (median, IQR, mean, SD), missing values, outliers, and anything that could violate the assumptions
   of the planned method (skewness, zero inflation, unequal variances, batch structure).
2. **Justify the method in one or two sentences:** why this approach over the main alternatives,
   which assumptions it needs, and how the descriptive part supports them.
   Example: "Wilcoxon instead of t-test: counts are zero-inflated and skewed (see 03_violin_counts)."
3. **Run and report fully:** test or model, n, effect size with confidence interval where possible,
   p-values with multiple-testing correction (state the method).

Also:
- The unit of replication is the biological sample/animal, not the cell. For comparisons between conditions,
  use pseudobulk or mixed models; never treat cells from one animal as independent replicates.
- If the descriptive part shows the planned method is not appropriate, stop and say so before continuing

## 9. Reproducibility and environments

- Every result must be traceable to: input data (checksum/accession), committed code, parameters, seed and environment
- Set random seeds from `params["seed"]` (`config/params.yaml`) for every stochastic step
  (PCA solvers, neighbors, UMAP, Leiden/Louvain, scVI training, `set.seed()` in R)
- Never hard-code paths: use `src/paths.py` (Python) or `here::here()` (R) for project paths,
  and the variables from `refs.env` for reference files
- Never hard-code analysis parameters (thresholds, resolutions, number of PCs): read them from `config/params.yaml`
- Every output in `results/` must be regenerable by running the code; no manual edits to outputs
- Environments: Python and R packages are installed with mamba via `environment.yml`
  (conda-forge `r-*`, bioconda `bioconductor-*`). Do not add, upgrade or remove packages without asking.
  When agreed, add the package to `environment.yml` with a one-line comment on why.
- Before a result run on the full data, save the exact environment:
  `mamba env export > environment.lock.yml` (commit it with the result)
- End each notebook by printing package versions
  (Python: `session_info.show()`; R: `sessionInfo()`)
- Parameter values stated in methods or used for decisions come from what the tool recorded for the run
  (saved arguments, logs) or from its source code; help texts can be outdated

Methods text (`docs/methods.md`):
- A publication-ready methods text from which another person can rebuild the analysis without the code:
  data with accessions, every step in run order, tool versions, parameters, and verified citations
- Label every setting: [default] (the tool's default or recommended procedure), [custom] (changed on purpose,
  with the reason) or [project] (own processing, no tool default exists); end with a table of all deviations
  from defaults
- Update it in the same change as the code, parameter or decision it describes; values known only after the
  full run are marked [TO FILL]

## 10. Notebooks

- Python notebooks and R notebooks (R kernel, IRkernel) are both `.ipynb`, so all analyses look and work the same
- Start each notebook with one markdown cell containing:
  - purpose (one sentence)
  - inputs (with their `NN_` origin) and outputs
  - a numbered workflow summary: one sentence per section, matching the section headings below it
- Each section starts with a markdown heading and at most 1–2 sentences: what it does and, if not obvious, why
- One task per cell
- Notebooks mostly load data, call functions from `src/` or `R/`, and plot; reusable logic goes into function files
- A notebook must run top to bottom on a fresh kernel; never rely on hidden execution state
- After a notebook has run, save it and export an `.html` copy with outputs next to it:
  `jupyter nbconvert --to html notebooks/NN_name.ipynb` (creates `notebooks/NN_name.html`)
- Notebook outputs are NOT committed to git: `nbstripout` strips them from `.ipynb` on commit, and
  `notebooks/*.html` is in `.gitignore`. Do not disable or bypass this. (Outputs may be committed deliberately, by me,
  at the end of the project.)

## 11. Function files (`src/` and `R/`)

Functions are organised in three levels, the same way in both languages:

| Python | R | Contains |
|---|---|---|
| `src/common.py` | `R/common.R` | Functions used, or likely to be used, by more than one notebook (e.g. `read_fasta`) |
| `src/nbNN_name.py` | `R/nbNN_name.R` | Functions used by one notebook only |
| `src/plotting.py` | `R/plotting.R` | All plotting functions, shared colors and style |
| `src/paths.py` | — | Project paths and references only |

- Every function has a short docstring (Python) or roxygen comment (R): description, inputs, outputs,
  and a `Used in:` line listing every notebook or script that calls it
  ```python
  def read_fasta(path: Path) -> dict[str, str]:
      """Read a FASTA file into a dict {sequence_id: sequence}.

      Used in: 02_orthologs.ipynb, 05_promoters.ipynb
      """
  ```
  ```r
  #' Read a FASTA file into a named character vector.
  #'
  #' Used in: 06_deseq2.ipynb
  read_fasta <- function(path) { ... }
  ```
- Update `Used in:` whenever a notebook starts or stops using a function
- When a function in `nbNN_*` becomes needed by a second notebook, move it to `common` and update imports and `Used in:`
- Colors for the same species/condition are defined once and match between `src/plotting.py` and `R/plotting.R`

## 12. Scripts, workflows and logs

- Scripts in `scripts/` are thin: they parse arguments, call functions, and write outputs
- Heavy, fixed, repeated steps (alignment, counting, reference building, OrthoFinder) go into a workflow
  in `workflows/` once they are stable; exploratory analysis stays in notebooks
- A workflow runs completely with one command and a sensible default (e.g. `bash scripts/run_workflow.sh <data>`).
  Parts are left out with named modes (e.g. `no_qc`), not by listing targets; single steps stay available as an
  advanced option. Unknown options stop with a clear message.

Every script writes two logs per run to `logs/`, both with the step prefix and a timestamp:

1. **Full log** `NN_scriptname_YYYY-MM-DD_HHMM.log` — everything, for debugging:
   command and arguments, start and end time, input and output paths with checksums, parameters,
   software versions, all tool output, warnings and errors.
2. **Human-readable report** `NN_scriptname_YYYY-MM-DD_HHMM_report.md` — short, for me:
   - what the step did, in order
   - choices made and why (one line each)
   - numbers in and out at each step (e.g. cells / genes / reads before and after filtering)
   - **caveats**: warnings, unexpected values, anything removed or skipped, assumptions that may not hold
   - output files produced

If a run fails, both logs must still be written, with the failure stated at the top of the report.

## 13. Figures

- Colorblind-friendly palettes; the same color for the same species/condition in every figure
- Label axes with units; include n in titles or legends
- Save both `.png` (quick view) and `.pdf` (publication) to `results/figures/`, with the `NN_` prefix
- No sample-identifying information in figure labels unless approved

## 14. Code style

IMPORTANT: I must be able to read, understand and revise all code myself. Simple beats clever.
- Use established packages (Python: numpy, pandas, scanpy, anndata, scipy, matplotlib, seaborn;
  R: Seurat, Bioconductor, tidyverse, ggplot2). Do not add a package when a few lines will do.
- Straightforward code: clear steps over dense one-liners, long chains or tricks
- No unnecessary abstraction: no classes, decorators, frameworks or wrapper layers unless clearly needed.
  A plain function is the default.
- Small functions that do one thing; descriptive names (`n_cells`, not `nc`)
- No defensive code for situations that cannot happen; handle real errors with a clear message
- Comments explain biological reasoning, statistical choices and data quirks; not what the next line does
- Python formatting is enforced by `ruff` (pre-commit); in R follow the tidyverse style guide
- Use the standard settings of tools and communities (formatters, linters, file formats) unless there is a
  stated reason not to
- When in doubt between two solutions, choose the one a biologist with basic programming would understand

## 15. Git

- Check `git status --short` before editing; keep commits small and focused, with a message that says why
- Never commit data, results, logs, notebook outputs, `.html` exports, `*.private.*` files or secrets.
  `.gitignore` and pre-commit hooks (large files, private keys) enforce this; do not bypass them.
- Do not rewrite history; do not push (I review and push)

## 16. Project-specific exceptions

- Section 7 (single-cell conventions) does not apply: this project has no single-cell data.
- Sections 6 and 10: the "sample sheet" is `metadata/genomes.tsv` (genomes and their roles); most steps are
  Snakemake rules run on the server, not notebooks. Only the summary step (09) is a notebook.
- Sections 3 and 11: no R code; the `R/` folder was removed (2026-12-11). If R is needed later, recreate
  `R/common.R` and `R/plotting.R` as in section 11.
- Section 8: comparisons of annotation quality are descriptive (one annotation per genome, no replicates);
  no statistical tests are planned.
- Section 9 (environments): only the main environment comes from conda (`environment.yml`, `croc_toga2`: Snakemake,
  Nextflow, Python libraries, step 00 tools). Every tool of steps 02–08 runs in an Apptainer container listed in
  `config/containers.yaml`, pinned by sha256 digest; the TOGA2 image is built from `workflows/containers/toga2.def`.
  `scripts/fetch_containers.sh` fetches and tests them on each machine. The workflow runs on Linux only: on the Mac
  inside the Lima VM (amd64 images through Rosetta), on the server with SLURM. Lock files of the main environment
  are exported on the server (`environment.lock.linux-64.yml`) and are only used to recreate it on Linux.
