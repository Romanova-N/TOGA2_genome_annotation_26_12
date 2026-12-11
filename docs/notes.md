# Project notes

Dated log of decisions, problems and results. Newest at the top. One short entry per event.
The current summary is in `HANDOFF.md`; this file keeps the history.

Format:

```
## YYYY-MM-DD — step NN
- Decision / finding / problem, in one or two lines
- Reason or evidence (link to notebook, report or paper)
```

## 2026-12-11 — open questions, second pass (code changed, mock not yet rerun)

- Isoform threshold 0.5 (owner). U12 acceptor profile: step 04's `prepare-input` writes a full profile set computed
  from the reference annotation, incl. its own `nonCanon_U12_acceptor.tsv`, which step 06 used so far; it also writes
  `equiprobable_acceptor.tsv`, identical (md5) to the developers' default `nonCanon_U12_acceptor.tsv`. Step 06 now
  passes it with `--cesar_non_canon_u12_acceptor`.
- Step 08: TOGA2 proteomes only from FI,I,PI,UL projections (`proteome.toga2_classes`), reported per run.
- S2 had no decorator track (inactivating mutations in the browser): our step 07 JSON left out `decorator_bigbed`;
  integrate (TOGA2 2.0.12) supports it. Fixed.
- Step 10 now runs in the TOGA2 image and also rebuilds the UCSC BigBed files (annotation + decorator) with NCBI
  names, with TOGA2's own bedToBigBed options and schemas; sequence names are also replaced inside other columns
  (query region, HTML exon alignment, decorated item); search index .ix/.ixx copied (no sequence names in it);
  `10_<S>_chrom.sizes` written. Tested on the existing mock S1 output (`tools/test_step10/`): 148 annotation and
  9 decorator records, round trip identical, no tool-safe name left.
- Figure list confirmed by the owner (`docs/project_context.md`); companion data question dropped.
- Dry run (mock): 18 jobs (prepare-input, both TOGA2 runs, integrate, step 08 proteomes/BUSCO/OMArk, step 10);
  chains and SpliceAI not rerun.

## 2026-12-11 — open questions, first pass

- Decided (owner): keep OpenSSL 1.1.1w; integrate settings (C. siamensis priority, FI,I,PI,UL) and TOGA2 classes per
  query gene confirmed, both stated in the new `docs/methods.md`; follow the TOGA2 developers' equiprobable CESAR
  profile for U12 acceptors (not yet implemented, needs a mock rerun from step 04).
- Server questions stay open until a server works.
- Isoform threshold: prepare-input keeps an isoform if its CDS >= threshold x the gene's longest CDS (`--help`,
  TOGA2 2.0.12). Rough count on the full RefSeq GFFs (`tools/count_isoforms_by_threshold.py`, other prepare-input
  filters not applied): C. siamensis 20,664 genes / 48,128 isoforms, dropped at 0.8 = 2,313 (1,152 genes),
  at 0.5 = 297 (166 genes); alligator 20,269 / 48,040, dropped 2,656 (1,500 genes) / 476 (260 genes). Owner
  considers 0.5; undecided.

## 2026-12-11 — S2 with UTRs
- S2 had no UTRs (0 of 154 GTF transcripts; S1: 126 of 148) because step 07 gave `integrate` the CDS-only
  `query_annotation.bed` of each run. TOGA2's help accepts either file; in its code (2.0.12) `integrate` picks
  projections by CDS coordinates (thickStart/thickEnd) and coding exons from `exon_meta`, and copies the BED lines
  unchanged. Decided (owner): use `query_annotation.with_utrs.bed`. UTRs are projected from the reference
  annotation, not observed in C. rhombifer.
- Mock rerun of step 07 and the S2 parts of 08/10: same 154 projections, identical CDS blocks, identical proteins,
  same gene table rows (order differs); 136 of 154 transcripts now with UTR.
- BUSCO protein mode on S2 crashed again in one hmmsearch call (segfault, -11), this time with no other job
  running: an intermittent crash of the amd64 hmmsearch under Rosetta in the VM (2 of ~11 BUSCO protein runs so
  far), not load-related. BUSCO stops with an error (no silent wrong result); resumed with `--retries 1`.

## 2026-12-11 — step 02 dropped
- The 512 GiB server is down; the other server has 16 cores / 251 GB, too little for FCS-GX (database 470 GiB).
- NCBI publishes its own FCS-GX screen of the query (`..._fcs_report.txt` in the assembly's FTP folder): run
  2023-08-30, database 2023-01-24, 97% of the assembly assigned (reptiles, birds), no sequence flagged.
- Decided (owner): no own contamination screen; the methods cite NCBI's screen. Nothing downstream used step 02
  (report only; later steps always used the original assembly), so no result changes.

## 2026-12-10 — SpliceAI memory, chain runtime
- Decided (owner): `spliceai.memory_limit_gb_full` 24 -> 12 GB (mock peak 3.3 GB per process; "to be safe");
  old TOGA2 image (bigWigToWig 482) deleted.
- Why step 05 took 21 min instead of ~9 h: not less work. Same fill program (Python `repeat_filler`, called once per
  chain gap with lastz), same fill settings (chainMinScore 1000, --unmask, K=2000 L=3000; v2.0.9's
  `fill_chain_min_score` 25000 was never used, v3 removed it as dead), same 1,000 fill jobs, same output (6,497
  chains for C. siamensis in both; alligator 7,016 vs 7,012). New fill jobs: median 2.5 s, max 8 s, 2,000 tasks
  (fill + score) in 18 min, 5 at a time (4 GB cap per job). Old: 9.3 h, 3 at a time (16 GB request) -> ~95 s per
  job on average, ~40x slower per job. Old per-job times were not recorded (Nextflow on macOS reports none), so the
  cause is not proven. Most likely the old Mac was overloaded: BUSCO protein mode, 2 min on an idle Mac, took 4.7 h
  during the same hours.

## 2026-12-09 (evening) — SpliceAI fixes, step 10, overnight mock run
- Decided (owner): no step 03 at all (existing soft-masking kept); step 02 (FCS-GX) on the full data only; the
  overnight mock run (steps 04–08 + 10 in the VM); a step that puts NCBI sequence names back into the final files.
- SpliceAI, problem 1: `toga2.py spliceai` with `-nc <config file>` but no `--nextflow_exec_script` launches
  `nextflow None` and no job runs (TOGA2 2.0.12 bug; the old project passed no -nc). `-nc` removed for spliceai;
  TOGA2's own config is used (local executor, 1 CPU + `--memory_limit` per job).
- SpliceAI, problem 2 (the reason no TOGA2 run so far used SpliceAI): TOGA2 reads the tracks with
  `bigWigToWig -bed=<regions> -header ... | awk ...`. conda's bigWigToWig 482 (in our image) answers "-bed is not a
  valid option"; TOGA2 hides the failure and runs without SpliceAI. The TOGA2 repository ships its own
  `bin/bigWigToWig` (UCSC v489, has -bed); our image had replaced it with conda's. On the Mac that v489 file is a
  Linux program (the earlier finding). Proof from TOGA2's own output: old Mac mock runs, `meta/exon_meta.tsv.gz`:
  0 of 3,100 splice sites per reference with a SpliceAI probability.
- Fix (works): keep TOGA2's v489 binary (sha256 checked), with its libraries: libmariadb3/FreeType/libpng from
  Ubuntu, OpenSSL 1.1.1w + libiconv 1.18 from conda-forge in a small separate environment (`ucsc_libs`), used only
  through a wrapper script. (Downloading UCSC's current binary was refused by the agent's permission system:
  unpinned binary; bioconda has only 482.)
  Image rebuilt (19:48, `logs/fetch_containers_2026-12-09_1954_report.md`: all checks OK, `toga2.py test` OK);
  the build stops if a library is missing or `-bed=` is absent. On the mock tracks (SpliceAI rerun in the VM,
  37 min) TOGA2's read now returns the same splice sites as a plain read (check script below). Old image kept
  as `tools/images/toga2.bigwigtowig482_old.sif` (deleted 2026-12-10, owner). OpenSSL 1.1.1w is end-of-life; the
  library is loaded but bigWigToWig only reads local files here.
- New checks (step 06): `scripts/06_check_spliceai_tracks.py` reads the 5 longest query sequences from each track
  with TOGA2's exact command and with plain bigWigToWig; on the full data it stops the TOGA2 runs if TOGA2 cannot
  read the tracks. Tested on the old tracks with the 482 image: "TOGA2 CANNOT read" (all 4 tracks fail; plain
  read finds 337–404 sites >= 0.5 per track). `scripts/06_spliceai_support.py` counts SpliceAI-supported splice
  sites in each TOGA2 run's exon table; tested on the old Mac run: 0 of 1,550 acceptors/donors -> "NOT used".
- Step 10 (`workflows/rules/10_ncbi_names.smk`, `scripts/10_ncbi_names.py`): S1/S2 BED, GTF, pseudogene BED and
  inactivating mutations with the query's NCBI names (`data/processed/<dataset>/10_<setting>_ncbi_names/`).
  TOGA2 joins two sequence names with '_' for mutations spanning exons (BIG_DEL rows): handled. Check: translating
  back gives TOGA2's file byte for byte. Tested on the old mock outputs: 9 files, no safe name left.
  Not translated: UCSC BigBed browser files (binary; rebuild from the BED if needed).
- Workflow bug fixed: `container_binds()` listed the bind folders in random (set) order, so the container command
  text, stored in the SpliceAI rule's params, changed between runs and Snakemake wanted to redo SpliceAI. Binds
  are now sorted; the SpliceAI container prefix moved out of params. The first overnight start was stopped after
  2 jobs; the stored metadata of the 4 finished tracks was cleared (`--cleanup-metadata`) so they are reused.
- Overnight run, second start (19:58): stopped after 15 of 49 jobs because one hmmsearch call inside
  `busco_proteins` (comparison proteome asin_ASM45574v1) crashed with a segmentation fault (-11). Not
  reproducible: the same call 10/10 OK, 150 other HMMs on that proteome OK. Most likely a one-off crash of the
  amd64 binary under Rosetta while the VM was fully loaded (Dardel runs x86 natively). Resumed 20:22 with
  `--retries 1 --keep-going` given on the command line for this run only (profile unchanged).
- Mock run result (20:22–21:01, 34/34 jobs OK, no retry needed). SpliceAI: TOGA2's read of the tracks = plain read
  (`results/tables/mock/06_crhom_ASM3850303v1_spliceai_track_check.tsv`); in both TOGA2 runs ~87% of acceptors/donors
  have a SpliceAI probability (1,354/1,550 C. siamensis; 0 in the old conda runs). Step 10: S1 6 files, S2 3 files
  (integrate writes no pseudogene/mutation files), round-trip OK. QC table close to the old mock run (S1 identical;
  S2 145 vs 146 proteins, chains now from v3.1.7). PRANK/IQ-TREE found by TOGA2, but no gene-tree job was needed
  on the mock (not tested). Runtimes: `docs/resources.md` (chains 21 min per reference, was ~9 h).
- SpliceAI memory, measured on the mock (`toga2.py spliceai -j 8 --memory_limit 12`, rerun into `tools/`, 34 min):
  largest single process 3.3 GB (GNU time max RSS); whole VM at most 4.5 GB used with up to 8 jobs. The tracks
  were byte-identical to the first run (deterministic). For the owner's choice of `spliceai.memory_limit_gb_full`
  (now 24 GB): mock chunks may be smaller than full-genome ones (TOGA2's chunking not checked), so keep a margin.

## 2026-12-09 — Mac VM set up, containers fetched
- Decided (owner): make_lastz_chains v3.1.7; own TOGA2 2.0.12 image with the CESAR patch (later perhaps test
  further and report the CESAR buffer and SpliceAI pipe issues upstream); VM recreated with restricted mounts;
  SpliceAI memory per chunk (`spliceai.memory_limit_gb_full`, now the tool default 24) set after measuring the mock
  run; FCS-GX usage reporting checked in the image.
- Lima VM `apptainer` recreated: vz + Rosetta, 10 CPUs, 24 GiB, 100 GiB disk; mounts only the project folder
  (writable), `~/Server/ref_sequences` and `~/Server/databases` (read-only). Checked: project writable, databases
  read-only, `~/.ssh` not visible, query assembly readable.
- `refs.env` now lives in `~/Server/ref_sequences/` (`~/refs.env` links to it), with full paths only (the VM's
  `$HOME` differs). It was deleted by accident during the move and recreated by the owner (paths taken from old
  logs). In the VM, non-interactive `limactl shell` does not set `REFS_ENV` (`.bashrc` returns early,
  `/etc/environment` had no effect): pass `env REFS_ENV=...` with every command (`docs/server_run_guide.md`).
- VM software: Miniforge (conda 26.9.4) + `croc_toga2` from `environment.yml`: Python 3.12.16, Snakemake 9.24.0,
  Nextflow 25.10.4; Apptainer 1.6.0; Ubuntu kernel 7.0 aarch64.
- `scripts/fetch_containers.sh` (report `logs/fetch_containers_2026-12-09_1705_report.md`): busco, omark, fcs_gx,
  repeats and make_lastz_chains images pulled (5.2 GB); versions BUSCO 6.1.0, OMArk 0.5.0 + OMAmer 2.1.2,
  RepeatMasker 4.2.6, RepeatModeler 2.0.9, lastz 1.04.52, chainc 0.0.1. make_lastz_chains v3.1.7 test data under
  Nextflow 25.10.4 + Apptainer (amd64 via Rosetta): OK, 31 chains, 52 s.
- Script fixes during the runs: a grep without match ended the script silently under `pipefail` (fixed); failures
  are now collected and the run goes on, the failing line is printed on unexpected stops. The TOGA2 image build
  failed at once: Apptainer runs `%post` with `/bin/sh` (dash), which has no `pipefail`; now `%post -c /bin/bash`.
- FCS-GX reporting (read in the 0.5.5 image): `run_gx.py`, which step 02 calls, sends a usage ping to
  `ncbi.nlm.nih.gov/stat` only if `--phone-home-label` is given (no default; rule 02 never passes it). It does
  not read `NCBI_FCS_REPORT_ANALYTICS`/`DO_NOT_TRACK` (those are for the `fcs.py` wrapper; kept, harmless).
  `fetch_containers.sh` now fails if that code changes. Separate network use: with `--tax-id` it looks up the
  taxonomic division in the database's `blast_div.tsv.gz` first and only falls back to NCBI eutils if missing.
- TOGA2 image, second build: everything built (CESAR patch checks passed, models trained); its self-test failed
  only because Nextflow could not create `/root/.nextflow` (fixed: temporary `NXF_HOME`). Third build: image OK,
  but `toga2.py test` stopped at once: "Path to prank executable was not provided". The Mac install had run
  `make install_third_party` (PRANK + IQ-TREE 2, for gene-tree orthology resolution); the image recipe had left
  it out. Added, pinned: PRANK = `alejandrogzi/prank-msa` commit 8f129f5 (2025-11-17, "PRANK v.250331"; the
  installer clones the newest commit, this is the one the Mac got), IQ-TREE 2.4.0 checked against the Mac copy's
  sha256. Fourth build: GitHub connection broke during the TOGA2 clone (network); fifth build (63 min, the
  others ~10 min): OK, all checks pass, `toga2.py test` OK (3 projections, ~1 min, like on the Mac). Image 4.8 GB.
  `logs/fetch_containers_2026-12-09_1743_report.md`. The test data needs no gene trees, so PRANK/IQ-TREE only
  start-checked.
- Finding: on the Mac, TOGA2's `bin/iqtree2` was a Linux x86-64 program (the installer always downloads the Linux
  build), so it could not run there; in the container it can. As with SpliceAI, old Mac mock results may differ
  from new ones wherever TOGA2 builds gene trees.
- PRANK: `prank -version` (which TOGA2 calls at start) tries to fetch a version file from the defunct
  `prank-msa.googlecode.com`; nothing else is sent, and without internet it just prints "Can't get IP".
- Build note: Ubuntu packages (compilers, git, curl) come from the current Ubuntu 24.04 archive at build time and
  are not pinned; everything that ends up in the analysis (conda packages, TOGA2, PRANK, IQ-TREE) is.
- Compiler warnings kept for a possible upstream report: CESAR's `Profile__create("acceptor"/"donor")` passes
  short literals to a `char[20]` parameter (upstream code, untouched; not checked whether it reads past them).

## 2026-12-09 — container rebuild (new project folder)
- New folder `TOGA2_genome_annotation_26_12_containers`: tracked files of commit `68e22cd` + uncommitted
  `docs/notes.md`; data copied: `data/raw/` (1.5 GB) and `data/interim/00_mock/`. Git history not copied (the
  agent's sandbox cannot write `.git`). Owner, in the new folder: `git init -b main && git fetch
  ../TOGA2_genome_annotation_26_12 main && git reset FETCH_HEAD` (keeps the rewritten files as uncommitted changes).
- Rewritten for Apptainer: `config/containers.yaml` (images pinned by digest), `workflows/containers/toga2.def`
  (TOGA2 2.0.12 + CESAR patch), `scripts/fetch_containers.sh` (replaces `install_tools.sh`), container prefixes in
  rules 02–08, make_lastz_chains v3.1.7 run by Nextflow (step 05), TOGA2 on one node with the local executor
  (step 06), slim `environment.yml`, profiles without conda, `workflows/envs/` removed. Dry runs only.
- make_lastz_chains v3.1.7 keeps its alignment defaults only in an example params file (written out in
  `config/params.yaml`). Its wrapper script still passes the old chainCleaner option style to `chainc`; we use
  the pipeline's own `clean_chain_parameters` default (the new style).
- Finding: the old Mac mock TOGA2 runs very likely used no SpliceAI splice sites. TOGA2 reads the SpliceAI tracks
  with `bigWigToWig ... | awk ...` in bash without `pipefail`, so a failing `bigWigToWig` yields empty output and
  no error (`src/python/cesar_preprocess.py`, `modules/shared.py::_exec`); on the Mac `bin/bigWigToWig` was a Linux
  binary. The TOGA2 image links conda's `bigWigToWig` and `fetch_containers.sh` checks it starts. Mock results of
  step 06–09 in the old project should not be compared with new ones on this point.

## 2026-12-09 — decision: containers
- Owner decided to move to containers (server has Apptainer; e.g. make_lastz_chains v3 ships images). Rebuild of
  environments/rules planned for a later session. To check first: which official images exist, and whether
  make_lastz_chains v3 has the soft-masking bug patched in v2.0.9.
- Step 1 check (code reading, nothing built): make_lastz_chains v3.1.7 and v4.0.0 (released 2026-12-08) give
  LASTZ the .2bit directly or extract with twoBitToFa (keeps lowercase): no py2bit soft-masking bug. Upstream
  CESAR2.0 still has the 256-byte profile-path buffer. Newest TOGA2 image (ghcr.io/hillerlab/toga2_local) is
  2.0.10; 2.0.11 rewrote prepare-input (breaking) and 2.0.12 fixed CESAR memory estimates. Images exist for all
  other pinned versions (BUSCO 6.1.0, OMArk 0.5.0, AGAT 1.7.0, FCS-GX 0.5.5; biocontainers / ncbi).
- Lima VM: Claude's sandbox cannot drive it (blocked socket/ssh/sysctl). Excluding limactl would expose the whole
  home folder (VM mounted it writable); proposed instead: VM mounting only the project + database folders.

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
