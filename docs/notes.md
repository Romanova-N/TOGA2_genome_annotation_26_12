# Project notes

Dated log of decisions, problems and results. Newest at the top. One short entry per event.
The current summary is in `HANDOFF.md`; this file keeps the history.

Format:

```
## YYYY-MM-DD — step NN
- Decision / finding / problem, in one or two lines
- Reason or evidence (link to notebook, report or paper)
```

## 2026-12-09 — decision: containers
- Owner decided to move to containers (server has Apptainer; e.g. make_lastz_chains v3 ships images). Rebuild of
  environments/rules planned for a later session. To check first: which official images exist, and whether
  make_lastz_chains v3 has the soft-masking bug patched in v2.0.9.

## 2026-12-09 — steps 04–08 on the mock data, step 02 and server readiness
- make_lastz_chains v2.0.9 runs LASTZ **without soft-masking**: its new py2bit partition step opens .2bit files
  without masking (v2.0.8 passed the .2bit to LASTZ, which keeps it). Found from the mock run: 26x repeat-hit
  coverage, partition FASTA 0% lowercase vs 28% in our 2bit. Patched (`py2bit.open(..., True)`, 2 lines) in
  `scripts/install_tools.sh`; verified the patched code returns 26.9% lowercase. Owner to confirm (alternative:
  v2.0.8 unpatched).
- Mock chains after the patch: 6,497 (C. siamensis) / 7,012 (alligator) chains; ~9 h on the Mac, almost all in
  the fill step (1,000 jobs x 16 GB request = 3 at a time per reference).
- SpliceAI (toga2.py spliceai) on the mock query: 6.8 min, 4 bigWig tracks.
- TOGA2 run, first attempt: CESAR failed in every alignment job because the profile folder was a relative path
  (CESAR reads it relative to its own install folder). Rule now passes absolute paths.
- TOGA2 run, second attempt (alligator): 2 of 150 CESAR batches crashed (SIGTRAP, exit 133). Cause: CESAR writes
  `<cesar dir>/extra/tables/<clade>/<profile path>` into a 256-byte buffer even for absolute paths; our longest
  profile path (177 characters) made it 258. Same input works from a shorter path. On Linux this overflow may not
  stop the program but corrupt memory silently. Patched (buffer 1024, bounded writes; `scripts/install_tools.sh`).
- OMArk .sum parser rewritten against a real mock output (first version had guessed the format).
- After the patch, mock steps 06–08 ran: TOGA2 ~1.5 min per reference, integrate < 1 min, step 08 6 min.
  Split genes: TOGA2 joins pieces from several scaffolds into one projection (BED pieces `$1`, `$2`, ...;
  integrate also adds `$n` to protein names); step 08 code now handles both (a first version would have dropped
  them silently). S2 TOGA2 classes: integrate writes no loss table, so classes are counted per query gene (best
  projection's BED colour) for S1 and S2 alike; proposal for the owner.
- BUSCO protein mode on mock: 2 min (idle Mac) to 4.7 h (while chain jobs ran): CPU/RAM contention, not data size.
- Notebook 09: code runs top to bottom as a script (6 figures, summary table); the Jupyter kernel cannot start
  in the agent's sandbox (no local ports), so the executed notebook + HTML are left to the owner.
- BUSCO 6 sends anonymous usage statistics at the end of each run: now `--opt-out-run-stats` (sandbox had blocked
  them, nothing was sent). OMArk downloads the NCBI taxonomy on first use: now one rule, md5-checked, resumable.
- Step 02 FCS-GX rule written from the bioconda 0.5.5 package source (command, report name and header checked);
  query taxid 184239 from NCBI's assembly report; summary script tested on a hand-made report; dry runs only.
- Heavy full-data jobs (FCS-GX, RepeatModeler/Masker, SpliceAI, chains, TOGA2 runs) refuse to start without
  `heavy_confirmed=yes`, which only `scripts/run_workflow.sh` passes after a y/N question. Full data on the Mac is
  refused by the wrapper. Server guide: `docs/server_run_guide.md`.

## 2026-12-08 — server preparation
- Decided (owner): all RefSeq isoforms as TOGA2 input; SpliceAI is used; heavy full-data steps (FCS-GX,
  RepeatModeler/Masker, SpliceAI) must ask for explicit confirmation before starting; FCS-GX developed as far
  as possible locally, otherwise prepared for the full data.
- `download_data.sh` now also fetches the query assembly if CRHOM_GENOME_FA is missing (tested with E. coli in a
  scratch copy); NCBI's file unpacks to the same md5 as the Mac copy (6c67f0f4...).

## 2026-12-08 — steps 01 and 03 (workflow)
- Decided (owner): no re-masking; existing soft-masking kept for all three genomes; step 03 not run on full data.
- Snakemake workflow started: `workflows/Snakefile`, rules 01 and 03, profiles `local` (10 threads, 24 GB) and
  `slurm` (untested). Targets must come before `--config dataset=...` (it reads all following words).
- Step 01 on full genomes (3 min): values match NCBI assembly stats (rAllMis1 total, scaffold and contig N50; query
  scaffold/contig N50). Soft-masked: query 30.6%, C. siamensis T2T 34.9%, alligator 31.6% (report in logs/full).
- Step 03 environment built by Snakemake as osx-64 (CONDA_SUBDIR set in the Snakefile on Apple Silicon); all
  RepeatModeler -LTRStruct tools present; programs start under Rosetta. Agent sandbox needed HOME redirected
  because conda writes `~/.conda/environments.txt`; not needed in a normal terminal.
- Server: no runs for now (migration planned).

## 2026-12-08 — step 00 (mock data)
- `scripts/00_make_mock_data.py` written (functions in `src/nb00_mock_data.py`, `src/common.py`, `src/paths.py`)
  with the owner-approved rules (median-gene-count window; >= 50% aligned at MAPQ >= 20; 500 random genes).
- First run kept 2,792 query scaffolds (238 Mb) for a 10 Mb region: the query had been aligned to the region,
  so MAPQ only measured uniqueness within 10 Mb and repeats passed (median identity 20%, region depth ~10).
  Fixed by aligning the region to the whole query: 42 scaffolds, 10.1 Mb, 99% of the region covered once.
- Checks: GFF shift verified by translating the region genes (151/151 C. siamensis and 153/154 alligator proteins
  identical to NCBI; the one difference is an NCBI-corrected genome indel); two runs give identical md5s.
- Caveat in report: 2 alligator GFF lines keep chromosome coordinates inside `transl_except=` attributes.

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
- Download run on the Mac OK (`logs/download_data_2026-12-08_1544_report.md`), ~1 h, no warnings. Checked:
  accessions, assembly names/levels (assembly reports) and annotation releases (GFF headers) match
  `metadata/genomes.tsv`. md5s copied to `data/README.md`.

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
