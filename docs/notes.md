# Project notes

Dated log of decisions, problems and results. Newest at the top. One short entry per event.
The current summary is in `HANDOFF.md`; this file keeps the history.

Format:

```
## YYYY-MM-DD — step NN
- Decision / finding / problem, in one or two lines
- Reason or evidence (link to notebook, report or paper)
```

## 2026-12-08 — stage B (downloads)
- `scripts/download_data.sh` written: NCBI files (curl from the FTP site, md5-checked) into `data/raw/<genome_id>/`,
  BUSCO `sauropsida_odb10` (2024-01-08) and OMAmer `LUCA.h5` (Zenodo 20814376) to the `refs.env` paths.
- Owner: project genomes in `data/raw/`, not the shared reference folder; download must survive sleep/disconnect
  -> background start ignoring the hang-up signal, `caffeinate` on the Mac, retries for ~1 h, resume on rerun.
- `datasets` CLI not used: in the agent sandbox it fails the macOS certificate check; the FTP route is simpler,
  resumable and has md5 lists. `nohup` not used: on macOS it can refuse to start ("can't detach from console").
- Tested in a scratch copy (one comparison genome, BUSCO lineage, 52 MB OMAmer file): survives hang-up, stops at
  once on `kill`, resumes a partial file, skips finished files. `data/raw/` of the project not touched.
- Decided (owner): OMAmer database `LUCA.h5` (OMArk's default), not `Metazoa.h5`.

## 2026-12-08 — stage A (software)
- install_tools.sh run 6: OK. Stage A done on the Mac (TOGA2 test + make_lastz_chains test pass).
- install_tools.sh run 5: TOGA2 test run finished successfully on macOS arm64; all 22 UCSC tools start.
  make_lastz_chains test failed; three v2.0.9 quirks found and handled (test run end-to-end in a temp folder):
  missing `twobitreader` (added to env); Nextflow 26 rejects its old script syntax (`NXF_SYNTAX_PARSER=v1`);
  FASTA input / dotted names -> 2bit v1 it cannot read (give it 2bit v0 with dot-free names, made by us).
- install_tools.sh run 4 failed at once: empty bash array under `set -u` (macOS bash 3.2) -> rewritten without arrays;
  platform for croc_lastz_chains now set with CONDA_SUBDIR (`mamba env update` has no --platform).
- install_tools.sh run 3: build OK; TOGA2 test failed: bioconda UCSC tools 502 (osx-arm64 build hfacdf8b_0) link to
  /opt/homebrew libpng/liblzma and do not start. Fix: UCSC tools pinned to 482 (clean arm64 build) in main and TOGA2
  envs; croc_lastz_chains made as osx-64 on Apple Silicon (chainCleaner/chainScore exist only as 502). Script now
  checks that every UCSC tool starts.
- Tested TOGA2 build steps directly: build_c, CESAR2, Cython, Rust OK on macOS arm64; train_models failed
  (xgboost needs libomp) -> llvm-openmp added to workflows/envs/toga2.yml. install_postoga untested.
- install_tools.sh run 2: TOGA2 Python packages installed; CESAR2 compiled, but its Makefile's final
  `mv CESAR cesar` fails on macOS (case-insensitive disk, same file). Script now checks the program runs instead.
- install_tools.sh run 1 failed at TOGA2 pip step: requirement `importlib` (Python-2-era PyPI backport) cannot
  build on Python 3; script now skips that line. Rest of TOGA2 requirements resolve on macOS arm64 (pip dry-run).
- Environment files written; dry-run solves on osx-arm64 and linux-64. AGAT, OMArk, RepeatModeler have no
  Apple Silicon build (missing perl/pysais dependencies) -> osx-64 builds via Rosetta on the Mac.
- make_lastz_chains v2.0.9 needs Python <3.11 -> own environment. TOGA2's Makefile downloads Linux-only UCSC
  binaries -> replaced by conda builds (`scripts/install_tools.sh`).
- make_lastz_chains README: NCBI masking "NOT sufficient", RepeatModeler recommended for all genomes -> open question.

## 2026-12-08 — setup
- Decided: mock = matched regions (C. siamensis region → query scaffolds via minimap2 → alligator region via gene
  symbols); make_lastz_chains v2.0.9 (container-free); FCS-GX on the server's 512 GiB / 48-core node.
- Local scope: real local runs of all tools that install on macOS (levels 1–3); budget 10 threads / 24 GB.
- Local runtime estimate and server CPU/RAM recommendations written to `docs/resources.md`.
- make_lastz_chains v3.x lists Docker/Apptainer as a requirement; container-free routes found (conda profile, v2.0.9).
- Clarified: only S1 and S2 are analysed; the alligator TOGA2 run is a technical input of `integrate`.
- Conda env model: one hand-written `environment.yml` used locally and on the server; Linux-only tools separate.
- Runtime estimate required before every server run. Bioconda check: most tools have macOS arm64 builds;
  FCS-GX is Linux-only, so local testing scope is reopened (see `HANDOFF.md`).
- Context files filled after interview: plan (steps 00–09), genome sheet, data registry, config skeletons.
- Key decisions (S1/S2 references, FCS-GX only, masking decided after check, BUSCO odb10 + OMArk,
  RefSeq-only comparison recomputed uniformly, Snakemake, local dry-run only) recorded in `HANDOFF.md`.
- Facts checked via NCBI Datasets API on 2026-12-08: GCF_062067050.1 = C. siamensis Csi_T2T_1.0 (Complete Genome,
  RefSeq annotation 2026-11); query GCA_038503035.1 is scaffold-level (contig N50 99 kb) and contains lowercase.

## 2026-11-09 — setup
- Project structure and agent instructions (AGENTS.md, RULES.md, HANDOFF.md) set up.
