# Project notes

Dated log of decisions, problems and results. Newest at the top. One short entry per event.
The current summary is in `HANDOFF.md`; this file keeps the history.

Format:

```
## YYYY-MM-DD — step NN
- Decision / finding / problem, in one or two lines
- Reason or evidence (link to notebook, report or paper)
```

## 2026-12-27 — step 05: alligator chains restart at gap filling; chain cleaning stays off
- Decision (owner): chain cleaning stays off for both references, so S1 and S2 are processed alike; a later full
  rerun with cleaning stays possible (the results without it are kept). Agent's note: BUSCO measures completeness of
  conserved genes, so a good BUSCO score does not show that cleaning would change little; the reason that holds is
  the consistency of S1 and S2.
- The alligator run of the previous server stopped in gap filling (about 714 of 1,000 tasks by 2026-12-24, an
  expected count, not counted); its finished tasks cannot be reused (Nextflow's records hold the old paths). Its
  merged chains (after repeat removal, before gap filling; 19 GB) survived in the copied `work/` folder; the
  published bundle files are links to the old paths.
- New setting `chains.restart_from_merged_<dataset>` (full: the alligator): the pipeline's own checkpoint
  (`from: fill_chains`) starts at gap filling from `<interim>/05_<reference>_merged_chains/<names>.all.chain.gz`.
  The same subworkflow as in a full run, same parameters.
- Chain job sized to the account's 60,000 CPU-minutes (CPUs x time limit of running jobs): 128 CPUs x 7.5 h
  (57,600), 500 GB, up to 8 attempts (was 256 CPUs x 72 h, which never starts). Gap filling ~185 min per task, so
  2 waves (256 tasks) per attempt, ~4 attempts for 1,000 tasks plus scoring (rough estimate).
- Checked in the VM (tools/tests/fill_restart_2026-12-27): pipeline restarted from the mock alligator's merged
  chains: LASTZ and chain building skipped, 2,004 tasks OK, gap-filled chains identical to the mock run (md5,
  7,011 chains). Dry runs: the setting adds the merged file as input and stops with a missing-input message without
  it; mock with `--rerun-triggers mtime`: nothing to do. With Snakemake's default triggers the rule change reruns
  the chains of both references: on the server always use `--rerun-triggers mtime` and check the job list.

## 2026-12-27 — step 08: S1 QC, 6 of 8 OMArk jobs failed (taxonomy database missing on the new server)
- `full only_s1 --rerun-triggers mtime` (2026-12-26 20:53–21:44): BUSCO (8 protein jobs + genome mode, the genome
  job ~50 min at 96 GB), step 01, step 10 and OMArk for S1 and C. porosus OK; OMArk failed for the other 6
  proteomes, so the QC table was not written.
- Cause: OMArk reads the NCBI taxonomy from ete3's database in the home folder (`~/.etetoolkit/taxa.sqlite`). The
  marker of rule `omark_taxonomy` (`08_omark/ncbi_taxonomy_ready.txt`) was in the restored project, but the new
  server's home folder had no database, so every OMArk job tried to build it at the same time: broken downloads,
  "database is locked" (ete3 1.x `update_db`, read in the OMArk image). The first finished job (C. porosus) built it.
- ete3 writes `taxdump.tar.gz` and its temporary tables (`taxa.tab`, `syn.tab`, `merged.tab`) into the current
  folder, here the project folder; failed jobs leave them there.
- Next: check the database, remove the leftovers, rerun (only the 6 OMArk jobs and the QC table). Proposed for the
  cleanup round: rule `omark` stops at once with a clear message when the database is missing.
- Rerun done; notebook 09 run on the full data (owner set `DATASET = "full"` in the notebook; section 8 fails without
  S3, expected). Values in `results/tables/full/08_annotation_qc.tsv` and `09_summary_table.tsv` (not in git).
- Correction (agent): BUSCO genome mode of the assembly is a reference point, not an upper bound; S1 proteome mode
  scores higher, e.g. genes split across scaffolds that TOGA2 joins. Wording in notebook 09, methods and project
  context still says "upper bound" (change proposed).

## 2026-12-27 — step 11: UTRs only for split genes
- Step 11 rerun (250 GB) not applied: 4 checks passed (TOGA2's files reproduced, same projections, coding identical),
  but lines outside split genes changed too. Diagnosis on the server: every one of them is the patch's item 2 (minus
  strand, only one terminal exon present, UTR only gained, coding unchanged); the mock had none.
- Owner: add UTRs ONLY to genes split across scaffolds. `scripts/11_patch_utrs.py` now takes the patched program's
  lines only for the pieces of split genes ('$' in the name) and TOGA2's original line for every other projection, in
  the patched program's line order (bed2gtf takes a split gene's scaffold for its `gene` line from its first piece;
  TOGA2's own order is random); the report gives how many other projections the program changed (not used).
- Checked in the VM: unit test of the combining (an other projection changed by the program keeps its original line);
  mock copy as before (patched BED = notebook 11's and the full patched mock run's; rerun safe).
- Applied on the server (all checks OK). Owner, after the explanation of item 2 (TOGA2's own bug: on the minus
  strand the adjacent UTR needs both terminal exons): keep split genes only; the image patch for S2/S3 the same way.
- New `docs/toga2_issues.md`: 7 TOGA2 bugs and 5 design problems found so far, each with code location (checked in
  the image), mock example and workaround; for a report to the developers (owner asked to collect them).
- `full only_s1` dry run on the server listed `toga2_run`: without mode `resume_toga2_alignment` the TOGA2 command
  differs from the one Snakemake recorded for the resume run (code-change trigger). Proposed: `--rerun-triggers mtime`.

## 2026-12-26 (late night, 2) — step 11: first server job out of memory
- Step 11 job for S1 (4 CPUs / 64 GB) killed by SLURM after 2.7 min (OUT_OF_MEMORY, oom_kill) in the first UTR step
  (original program); nothing applied. The UTR program reads the 19 GB (compressed) chain file; mock: 54 MB peak for
  0.5 MB of chains. Rerun with 250 GB, the memory of the TOGA2 job in which TOGA2 ran this step.
- Owner approved the plan after S1 and suggestions a–d (summary in HANDOFF); keep the record of the move from the
  previous server in these notes. Step 11 rerun with 250 GB started.
- Found in the session history: on 2026-12-13 (previous server) all 7 BUSCO protein-mode jobs of the RefSeq
  proteomes were killed out of memory at 8 GB (gene model 13at8457), the rest of that QC run was cancelled, and the
  owner decided to skip BUSCO genome mode (that server counted memory as CPUs, next to whole-node chain jobs). The
  removal was never done or recorded. Now (owner): genome mode kept; full data: proteins 32 GB, genome mode 96 GB
  and 24 h (was 3 days, so it starts even if memory counts as CPUs here). Compute only.
- The error message hid the cause (no error output from a killed process): it now gives the exit code and the end of
  both outputs (checked in the VM).

## 2026-12-26 (late night) — steps 08, 11: UTR patch for the finished S1; QC of S1 alone
- Plan changed (owner): UTR patch for S1 now, then QC of S1 alone; S2/S3 later, after the owner tidies the code on
  the server and tests it with the mock and S2 (patched image and TOGA2's `-k` then).
- `--resume_from finalize` with the patched UTR program does not work on a finished run: TOGA2 deletes `tmp/` at the
  end (no `-k`), and finalize reads from it (mock copy: "Orthology summary file .../tmp/annotation_raw/
  orthology_classification.tsv does not exist"). The BigBed step also reads `tmp/`. A full S1 rerun needs 256-CPU jobs
  (account limit). Owner chose option 1: the patch on the final files, BigBed files left unpatched.
- New `scripts/11_patch_utrs.py`: keeps the unpatched BED with UTRs + GTF, reruns TOGA2's UTR step and GTF conversion
  (ProvisionalIsoformMapper + bed2gtf, as in `toga_main.create_gtf`) with the run's saved settings; applies only if
  the original programs reproduce TOGA2's files and coding parts / other genes are unchanged; moves step 10's folder
  aside. First test failed safely (nothing applied): bed2gtf's `gene` line of a split gene spans all pieces and changes
  with their UTRs, and carries no `$`; the GTF check now leaves out every line of split genes.
- Checked in the VM on a copy of the mock S1: all 6 checks pass; patched BED = notebook 11's, BED and GTF = the full
  patched mock run (notebook 11 section 7); other run files unchanged; 18 of 21 pieces gain a UTR (18 expected); rerun
  (also after step 10 was rebuilt) gives the same files; step 10's script on the patched folder changes only the 18
  split-piece lines. Notebook 11 rerun top to bottom after the refactor (same results).
- Mode `only_s1` now includes step 08 for S1 + the 7 RefSeq comparisons (QC table without S2/S3; a later run without
  the mode redoes it). Dry runs (mock all / only_s1, full only_s1): 8 BUSCO protein + 8 OMArk jobs, `--toga2 S1` only.

## 2026-12-26 (night) — steps 06, 10: S1 finished on the new server
- `full no_qc,only_s1,resume_toga2_alignment` with `PREVIOUS_PROJECT_DIR` set (`724c1bd`): one 40-CPU job, ~15:50–18:50,
  Snakemake 5 of 5 jobs done. All 40 rerun batches finished (40 new `.ok` markers; batch531 aligned TTN and KMT2C),
  then TOGA2's orthology steps (graph-based, then fine resolution with the `resume/` settings) and the final files.
- Step 10 report OK: every file round-trip identical; BigBed annotation + decorator rebuilt
  (`data/processed/full/10_S1_ncbi_names`). TOGA2's own summary: `<run>/summary.txt` (not copied here: unpublished).
- SpliceAI fully used: intact exons of FI projections 99.6% with a probability > 0 (mock: 99.6%), I 97.1%, PI 97.0%,
  UL 93.1%, L 83.5%; missing/deleted exons 14–32%. The table's overall 49% (acceptors) / 46% (donors) (mock: 87%)
  is low because 68% of its sites belong to projections without a TOGA2 class (on the mock: all discarded as
  SECOND_BEST); full-data check of those given to the owner (awk, per rejection reason).
- TOGA2 2.0.12 summary bug (for the developers' report): at the reference-gene level of the loss summary the
  percentages are divided by the number of projections, and "reference genes considered present / lost" print
  transcript counts and the projection remainder; the class counts themselves add up to the classified genes.
- `PREVIOUS_PROJECT_DIR` no longer needed (only the alignment resume read the old path).

## 2026-12-26 (evening) — all: new server set up; S1 resume as a smaller job
- Saved files copied straight from the previous server; `sha256sum -c` OK (8 files); restored in 6 min
  (`restore_saved_results.sh`, status OK); container images fetched and tested (TOGA2 SIF copied from the Mac VM,
  both test-data runs OK). `download_data.sh`: all NCBI files skipped as existing (dates kept).
- BUSCO's data server timed out from both the server and the Mac: the lineage archive `sauropsida_odb10.2024-01-08`
  was copied from the Mac instead (md5 9cc70aa5... = the md5 recorded when it was downloaded and checked on
  2026-12-08) and unpacked the way the script does; the script then skipped it.
- The S1 resume job (256 CPUs x 24 h) waited with `AssocGrpCPURunMinutesLimit`: the account allows 60,000
  CPU-minutes of running jobs in total, less than one node for 4 h; nothing else of the project was running.
- Fix (owner agreed): in mode `resume_toga2_alignment` the TOGA2 job asks for 40 CPUs, 250 GB, 24 h (57,600
  CPU-minutes; `toga2.resume_threads_full`, `resume_mem_gb_full`), with matching Nextflow settings in
  `06_toga2_nextflow_config/resume/`. Reason: each alignment batch is one script run on 1 CPU and only the 40 failed
  batches rerun (5 GB and 7 GB classes; ~2 CESAR jobs per failed batch vs ~584 per finished one), so more CPUs
  would stay idle. Results unchanged; the normal job size stays 256 CPUs / 700 GB.
- Checked in the VM: dry runs (full: 256 CPUs / 700 GB and the normal settings folder; resume: 40 / 250 GB and
  `-nc .../resume`); settings files of both sizes; mock resume with the `resume/` settings (2 batches made failed):
  TOGA2 reran only those and finished, outputs identical to the normal run (`query_genes.tsv`: same lines, other
  order).
- Open: the 72 h chain attempts of the alligator (256 CPUs) cannot start under this limit; owner asks the server's
  support to raise it.
- The resume job then started (40 CPUs) but all 40 batches failed within a minute: CESAR "Cannot open file" for
  `canon_U2_acceptor.tsv` at the previous server's project path. TOGA2's preprocessing stored that path in its 300
  binary `exon_storage.hdf5` files (`tmp/cesar_preprocessing_res`; 4,983,501 occurrences, all under
  `04_csia_Csi_T2T_1.0_toga2_input`); the restore script replaced the path in text files only (`grep -I`), and its
  check skipped binary files too, so it reported 0 left (agent's mistake).
- Fix (agent): optional `PREVIOUS_PROJECT_DIR` in `refs.env` adds the bind `<project>:<previous path>` to every
  container, so the old path leads to the same files; no saved file is edited, results unchanged. The restore
  script now counts binary files still holding the path and asks for the variable in its report. Checked: on the
  server, the TOGA2 image sees a profile file through such a bind (owner); in the VM, the bind appears in the
  commands only when set, and the restore test with a binary file reports it.

## 2026-12-26 (afternoon) — all: move to the new server
- The previous server ends 2026-12-31: its storage is deleted, scratch and home are not moved (the operators' migration
  pages); a service reservation of almost all nodes from 2026-12-27 kept the S1 resume job (pending) from starting.
  Job cancelled.
- Saved by the owner (tar files + sha256, made on the old server's transfer node): S1 TOGA2 folder (65 GB, incl. the
  500 finished batches), S1 chains (19 GB), SpliceAI tracks, step 04 files, steps 07-08 files, logs, results,
  Snakemake records, S1 chain settings (05_params.json, 05_nextflow.config: without them the S1 chains would rerun),
  data/raw and the query genome (original dates). The alligator chain run (484 GB) copied as it is. Not saved: the
  S1 chain run folder (735 GB; its result is the chain file).
- New server: nodes 256 CPUs / ~755 GiB (`cpu`), ~3 TB (`fat`), 3-day limit, no CPU-minute limit on the account,
  Apptainer 1.6.1 built in, SIF files. Settings changed (compute only, results unchanged): partitions, node job
  256 CPUs / 700 GB, chain attempts 72 h (up to 4), CESAR alignment memory per class 340/115/112/50/45 GB (all
  classes, 662 GB together). The TOGA2 image is the SIF built in the Mac VM (sha256 91063f82...), copied, not rebuilt,
  so the resumed S1 batches run the same build (`fetch_containers.sh --toga2-sif` now copies it).
- New `scripts/restore_saved_results.sh`: checks sha256, unpacks with the original dates and without
  `.snakemake/metadata` (Snakemake 9 counts a file without record as unchanged in code, params and inputs: read in
  its persistence code), leaves out TOGA2's Nextflow settings (rebuilt), puts the query genome in place, and replaces
  the old project path in the S1 TOGA2 job files. Tested in the VM on made-up data (tools/tests/restore_2026-12-26):
  dates kept, records and settings left out, path replaced in the job files only, files made here kept, second run
  refused. Dry runs with the new settings (mock: three modes; full: heavy jobs 700 GB in `cpu`, chains 4,320 min).
- Alligator chains: proposed to recompute (Nextflow's cache of finished tasks is tied to the old absolute paths).
  Not checked: everything on the new server itself.

## 2026-12-26 — step 06: TOGA2 S1 out of memory in alignment; resume of the failed batches
- Full, S1: chains done (215,725,467 chains, none dropped by the score-1000 filter). TOGA2 started 2026-12-25 11:58
  and failed 2026-12-26 03:51 (SLURM: OUT_OF_MEMORY, peak 211 GB of 220 GB, "82 oom_kill events"). 40 of 540
  CESAR alignment batches did not finish: batch500-539, i.e. all jobs of the 5 GB (20) and 7 GB (20) classes;
  TOGA2 lists them in `logs/failed_batches_<project>.tsv`.
- Cause: TOGA2 runs one Nextflow per memory class, all at the same time, and our Nextflow settings gave each class
  the whole job (220 GB): 73 x 3 + 20 x 5 + 20 x 7 = 459 GB planned. The kernel killed the largest jobs; Nextflow
  retried them once.
- Fix (owner chose option 1 of 3; the others: rerun everything, or continue without the failed batches, which
  would lose the largest genes): memory per class in total (`toga2.alignment_class_mem_gb_full`: 5 GB class
  85 GB, 7 GB class 119 GB, 17 jobs each at once; 16 GB left for the TOGA2 and Nextflow processes), and a new mode
  `resume_toga2_alignment`: TOGA2's own `--resume_from alignment --selected_alignment_batches <newest failed list>`.
  It keeps the 500 finished batches and all steps before them. The 3 GB class still gets 220 GB: open for S2.
- TOGA2 2.0.12 bug found in the test: the resume opens the job list of every memory class, also of classes
  without jobs (not written), and stops (FileNotFoundError; on the server the 10 and 15 GB lists are missing).
  The mode first creates an empty file for each missing list (the normal run skips missing lists). Worth
  reporting to the developers.
- Checked in the VM (tools/tests/resume_2026-12-26): mock S1 stopped before aggregation (`--halt_at
  aggregate_cesar_res`, 159 batches), two batches emptied and listed, then Snakemake in the new mode: TOGA2 skipped
  everything before alignment, reran the listed batches only (one partial job list, 3 GB class) and finished. All
  outputs identical to the normal mock run (query_genes.tsv: same lines, other order). Full dry run: resume
  arguments only in the new mode; the full Nextflow settings: 5 GB class 85 GB, 7 GB 119 GB, all else 220 GB. The
  mode is no code change for Snakemake (reason for the next normal run: only the mock chains).
  Not checked: the server run itself (40 batches at 85 + 119 GB).

## 2026-12-24 — step 05: chain cleaning out of memory; mode only_s1
- Full, C. siamensis: LASTZ, gap filling (1,000 tasks, 1.6 GB each: all 121 of the last wave ran at once) and
  scoring finished. Chain cleaning (CHAINC, chainc, one task on the whole chain file) was killed 10 times with
  exit 137 ("Killed") after 14-17 min each, alone in a 220 GB job (Nextflow could give it 216 GB): out of memory.
  Not the 3 h time limit.
- Its input is very large: gap-filled chains 19 GB compressed (estimate ~45 GB uncompressed; mock compression 2.4x).
  Chains before gap filling (after chain_antirepeat): C. siamensis 39 GB, alligator 37 GB uncompressed, so gap
  filling is not the cause (mock: +0.4%, 6,494 chains before and after). chainc's own benchmark: 0.72 GB of chains
  (3 M chains, human vs bat) -> 11 GB peak. The mock cannot show this: its query has only the 42 matched scaffolds.
  make_lastz_chains issue #124 (fragmented query) reports chain cleaning failing even at 700 GB.
- Test submitted by the owner: chainc alone on a 2 TB node (partition memory, 1700 GB; the nodes report
  1,812,960 MB, so 1790G was refused). Result: pending.
- chainCleaner (Suarez et al. 2017, doi:10.1093/bioinformatics/btx024) improves alignments of orthologous genes,
  e.g. exons hidden by alignments to pseudogenes; skipping it is a [custom] deviation. Mock: cleaning removed
  3 local alignments (~430 bp) and split 3 of 6,494 chains (not representative of the full data).
- Prepared for the restart (owner): `skip_clean_chain: true` now works in our workflow. The pipeline then writes no
  07_final file and skips its min-score filter, so step 05 runs the same `chaintools filter --min-score 1000` on the
  gap-filled chains. Cleaning kept: only partition_full/mem_gb_full change (memory, 1700). New mode `only_s1`
  (steps 04-06 and 10 for S1 only; no alligator, S2, S3, step 08 table): the alligator keeps its finished tasks
  and continues later; it shares no node with S1, but the project's CPU-minute limit and fair share.
- Checked in the VM (tools/tests/skip_clean_2026-12-24): dry runs mock/full with and without only_s1 (full
  only_s1: 13 jobs, one chain job, 220 GB, 810 min, main); pipeline with skip_clean_chain=true on the mock copy:
  all tasks cached, no CHAINC, exit 0; the filter command on the mock gap-filled chains: 6,494 of 6,494 chains kept,
  same chain headers; a changed skip_clean_chain reruns the settings rule (params trigger); pre-commit passed.
  Not checked: a full Snakemake run of the skip path on the mock (would overwrite the mock outputs).
- Decision (owner, evening): chain cleaning off (`skip_clean_chain: true`) for both references, since the 2 TB test
  had not started when the alligator's attempt ended; restart with `full no_qc,only_s1`. methods.md updated.

## 2026-12-23 — step 05: gap filling faster
- Full run, alligator (Nextflow log and trace, 2026-12-22): alignment and chain building done; gap filling
  (`REPEAT_FILLER`) = 1,000 tasks of 179-190 min each, peak memory "1.1 GB" in the trace (rounded: 1.05-1.15 GB), 1 CPU
  (330 alligator and 879 C. siamensis tasks). With 2 GB per task only 110 ran at once (memory-bound), and in a 12 h
  attempt only 3 of 4 waves finished: 330 tasks per attempt.
- C. siamensis (2026-12-23): 879 of 1,000 gap-filling tasks done, scoring started; both chain jobs waiting in the queue.
- Changed (owner): `REPEAT_FILLER` 2000 -> 1600 MB (128 at once, CPU-bound) and `chains.runtime_h_full` 12 -> 13.5 h
  (4 waves per attempt; 2 x 256 CPUs x 810 min = 414,720 <= 432,000). 512 tasks per attempt: alligator 2 more
  attempts instead of 3. Compute only, same chains.
- Checked in the VM: mock chains run twice, the second time with only the `REPEAT_FILLER` memory changed: all tasks
  cached, same session, final chains identical (md5) to the step 05 mock run; full dry run gives runtime 810 min.
- Applied on the server in two parts to keep the queue position: memory edited in the two waiting jobs' Nextflow
  settings files (read when the job starts); the attempt length after a Snakemake restart at an attempt boundary.

## 2026-12-21 — step 11: patch for the missing UTRs of split genes
- Bug (TOGA2 2.0.12, same file in `develop`): `utr_projector.rs` reads the chain number from the projection name; for
  pieces of a gene split across scaffolds (`transcript#gene#9,10$1`) this fails and they get no UTR
  (mock: S1 0 of 21, S2 0 of 19 pieces).
- Patch `workflows/containers/toga2_utr_fragments.patch`: the chain of a piece is found through its exons in
  `exon_meta`; 5'UTR only on the piece with the first exon, 3'UTR only on the piece with the last one. Not by the piece
  number: TOGA2 numbers only the pieces it writes, so `$2` is not always the second chain.
- Second bug in the same file, also fixed: the fallback for UTRs that do not align checked the wrong terminal exon on
  the minus strand. Can also change unsplit genes with one terminal exon missing (none in the mock).
- Mock result (notebook 11): 18 of 21 (S1) and 17 of 19 (S2) pieces now with UTR; the other 5 are middle pieces or have
  no UTR in the reference. Genes on one scaffold, coding parts, proteins, classes and orthology unchanged. Five
  special cases made from changed inputs also pass.
- `.pre-commit-config.yaml`: trailing-whitespace skips `*.patch` (the hook had changed the patch).

## 2026-12-16 — step 05: chain tasks did not fill the node
- Full run, C. siamensis, attempt of 2026-12-14 (Nextflow trace): in 12 h 15 LASTZ tasks finished and 199 were
  killed at the 30 min limit; exactly 9 ran at a time (pipeline: 24 GB per task in 216 GB). The retries (48 GB, 1 h)
  never started: new 24 GB tasks always took the freed memory first. So the chains could not finish.
- Task count: 20 reference parts x 401 query bundles (max. 100 scaffolds each) = 8,020 LASTZ tasks (rebuilt with the
  pipeline's `partition.py`; matches the log). From 70 finished tasks: time ≈ 0.014 min x reference Mb x query Mb,
  ~1,300–2,100 CPU-h in total, 13–17% of tasks over 30 min, longest ~1.5–2.5 h (estimates); peak memory 0.3–1.2 GB,
  growing with the reference chunk.
- Changed (owner): `chains.task_resources` in `config/params.yaml`, written into `05_nextflow.config` by the rule:
  LASTZ 1.6 GB x attempt and 10 h (128 at once), REPEAT_FILLER 2 GB x attempt and 6 h, CHAINTOOLS_SCORE
  8 GB x attempt (pipeline: 50 GB, 4 at once), `process_medium` 10 h. Compute only: same chains; finished tasks are
  kept on resume (their commands do not contain memory or time).
- Checked in the VM: Nextflow merges the block over the pipeline's config (`nextflow config`); mock dry run reruns
  `make_lastz_chains_settings` (code changed) and then the chains and everything after them. Not run on data.
- Scratch backed up to project storage as tar files before the server migration (owner).
- SpliceAI (full run 2026-12-12, `sacct` + `TOGA2.txt`): 9.6 h = 3 min preparation, 7.8 h predictions, 1.7 h
  aggregation. TotalCPU 282 h, i.e. ~36 CPUs busy during predictions = 18 jobs x 2 TensorFlow threads: TOGA2's
  Nextflow starts as many 12 GB jobs as fit in the job's memory. MaxRSS 61.5 GB, ~3.4 GB per job.
- Changed (owner; everything will be rerun): `spliceai.memory_limit_gb_full` 12 -> 4 GB, 55 jobs at once (~110 CPUs);
  predictions ~2.6 h (estimate). Compute only. Changing it reruns SpliceAI and everything after it.

## 2026-12-13 — step 05 on the server: job time vs the account limit
- SpliceAI (full) done in ~9.5 h incl. queue; track check passed.
- Both 7-day chain jobs stayed pending: `AssocGrpCPURunMinutesLimit`. The account's `GrpTRESRunMins` is cpu=432000;
  one whole node counts 256 CPUs, so a 7-day job (2.6 million) can never start; 24 h jobs fit one at a time.
- Changed (owner): chains in `main`, 12 h per attempt, `retries` 20 (2 x 256 x 720 = 368,640 fits both at once);
  each attempt continues with the finished tasks (`-resume`). Pipeline parameters unchanged, so the same chains.
- Consequence: the two TOGA2 runs (24 h each) run one after the other.
- Restarted 10:16: both chain jobs running. Compute nodes reach the NCBI FTP site (`srun ... curl -sI`: HTTP 200),
  so OMArk's taxonomy download (rule `omark_taxonomy`) can run as a SLURM job.
- BUSCO and OMArk images fetched on the server (temp and cache in scratch; in project storage the unpacking hit the
  file limit); tool checks OK.
- `run_workflow.sh` accepted only `stepNN` as a target, so `step08_comparisons` (QC without TOGA2 results: RefSeq
  annotations, BUSCO genome) was refused as an unknown mode; now `stepNN_<name>` is accepted too. Checked: mock dry
  run in the VM, 24 jobs (BUSCO, OMArk, BUSCO genome; no TOGA2 job).

## 2026-12-12 — server: mock rerun OK, full run start
- Mock rerun on the server with the one-job chains: all 15 jobs OK (~14 min).
- Download: the BUSCO lineage could not be unpacked in project storage (file limit); `BUSCO_DOWNLOADS_DIR` moved to
  scratch (owner).
- Full run (`full no_qc`) stopped at `toga2_prepare_input` (alligator): killed out of memory (8 GB) in intronIC
  (8 workers, whole reference genome). Full data now 64 GB; mock unchanged. Peak memory not measured.

## 2026-12-12 — step 05, server mock run
- Server mock run (scratch copy): steps 04, SpliceAI and the C. siamensis chains done; alligator chains failed:
  `sbatch: error: AssocMaxSubmitJobLimit` at REPEAT_FILLER (job arrays of 500; both references queued ~500 each,
  the next array was refused). An earlier attempt in project storage failed on its file limit.
- Changed (owner): step 05 runs as one job per reference with Nextflow's local executor (`executor.cpus` = job CPUs,
  `executor.memory` = job memory - 4 GB for the Nextflow head); mock 10 CPUs / 24 GB in `chains.partition_mock`,
  full 128 CPUs / 220 GB / 7 days in `chains.partition_full`. Pipeline parameters unchanged.
- Checked: dry run in the VM (mock, local and slurm profiles): 2 chain jobs with 10 threads, 24 GB, 4 h. Not yet run.

## 2026-12-11 — pre-commit
- First `pre-commit run --all-files` (owner, Mac): end-of-file fix in HANDOFF.md; ruff 0.16.9 (its default rule set
  is larger than older versions) fixed 35 findings automatically (unused `# noqa`, a loop -> `writelines`, ...) and
  reformatted 9 files; 27 left.
- Fixed by the agent: implicit string joins inside lists wrapped in parentheses (ISC004, ruff's own fix);
  `datetime.now().astimezone()` for log time stamps (DTZ005; same local time); `subprocess.run(..., check=False)`
  stated (PLW1510; the code checks the exit code itself). BLE001 (catching every Exception) switched off in
  `ruff.toml` with the reason. Now `ruff check` and `ruff format --check` pass.
- Tested in the VM (`tools/test_after_ruff.sh`): steps 01, SpliceAI count, QC table and step 10 rerun OK; QC table
  byte-identical; proteome script by hand gives identical S1/S3 proteomes; dry run afterwards: nothing to do.

## 2026-12-11 — notebook 09 on the VM mock results; ruff
- `tools/run_nb09.sh` (VM): notebook 09 run on a fresh kernel (6 s), HTML exported; 6 figures (png + pdf) in
  `results/figures/mock/`; labels S1/S2/S3 checked by eye. Test data: BUSCO values near 0% (500-gene subsets).
- ruff line length 120 kept (owner): new `ruff.toml` (ruff's default would be 88).

## 2026-12-11 — mock rerun in the VM (evening)
- `bash scripts/run_workflow.sh mock --retries 1` in VM tmux, 17:41–17:58: 22 jobs OK, no retries (console log
  `logs/mock/run_workflow_mock_2026-12-11_1741.txt`; first start 17:40 stopped at step 04, fix in the entry below).
- Dry runs of every mode (`tools/dryrun_modes_output.txt`): all 24, no_qc 13, no_ncbi_naming 21, no_spliceai_check
  22, no_qc,no_ncbi_naming 10, with_repeat_masking 35 (step 04 reads the 03 masked FASTA); with_fcs stops in the VM
  (no FCS_GX_DB_DIR, as expected).
- Threshold 0.5: no isoform rejected on either mock region (0.8 had rejected 8 for C. siamensis).
- Plumbing checks (test data, not for interpretation): 56 genes in S1, S2, S3; SpliceAI support ~86% of splice sites
  in both runs; step 10 round trip OK for all three. S2 and S3 proteomes have 1 protein each with an internal stop:
  the same alligator projection `XM_059717745.1#MARK1#3`, class UL, with a STOP and a 1-bp frameshift deletion
  (`inactivating_mutations.tsv`). Expected with `proteome.toga2_classes` = FI,I,PI,UL.

## 2026-12-11 — step 04: prepare-input without rejected items
- Mock rerun stopped at `toga2_prepare_input` (alligator): `rejected_items.tsv` missing. TOGA2 2.0.12 writes it only
  if something was rejected (`input_producer.py`); at threshold 0.5 nothing was on the mock region. Fix: the rule
  creates an empty file then (empty = nothing rejected); still a declared output, so an old file is never left over.

## 2026-12-11 — agent access
- AGENTS.md (project + template): `refs.env` is no longer treated as a credentials file; agents may read it but never
  copy its values into tracked files (owner). `config/refs.example.env` says: paths and site settings only.
- Agents reach the Lima VM with plain `limactl shell apptainer ...` calls (owner allowed `limactl` outside the sandbox).

## 2026-12-11 — legacy cleanup (owner's decisions on the audit list)
- Deleted: old mock outputs `07_S2_integrated/` + `07_S2_integrate_input.json` (old name of S3), `busco_101603.log`
  (project root), `metadata/samples.tsv`, `R/` (no R code; exception in RULES.md section 16), the empty
  `SPECIES_COLORS` placeholder, one-off helper scripts in `tools/` and the folders `test_step10/`, `s2_before_utr/`,
  `toga2_help/`, `tests/{ncbi_names,spliceai_support,spliceai_tracks}_test`. Earlier entries below that name these
  files describe what they showed at the time. Kept: images, make_lastz_chains, nextflow_home, the image tests of
  `fetch_containers.sh` and `spliceai_memtest/` (evidence for the 12 GB decision).
- Also deleted (owner): old-S2 (= integrated) outputs of steps 08 (`08_S2_*`, `08_busco/S2`, `08_omark/S2*`) and 10
  (`data/processed/mock/10_S2_ncbi_names`) and their logs in `logs/mock/`. The QC table keeps the old S2 row until
  the next mock run rewrites it.
- Steps 02/03: opt-in modes `with_fcs` and `with_repeat_masking` (comma-joined: both), not in `all`. With
  `with_repeat_masking` step 04 reads `03_<genome>_softmasked.fa` (Snakefile `masked_fasta()`); otherwise the
  original FASTA, so the default run is unchanged. Decision aid: the step 01 masking check run alone (`step01`);
  owner confirmed both the wiring and this reading of "a separate repeat check".
- `config/params.yaml` rewritten: one section per step in run order, every value labelled [default]/[custom]/
  [project] with unit. Moved: `toga2.relative_length_threshold` -> `prepare_input.relative_length_threshold` (same
  value, code updated); `repeat_masking.genomes_mock/genomes_full` -> `genomes` (the mode is the switch now).
  Removed (never read): `mock.reference_region`, `busco.mode_annotations`, `busco.mode_assembly`,
  `proteome.isoform_rule` (longest is fixed in the code; now a comment). `check_min_prob` comment corrected (report
  only; TOGA2's default 0.02), also in the check script's help and report text.
- `Used in:` lines checked against the callers with a script; fixed md5_of, run_command, start_step_log,
  write_step_report, n50, safe_name, open_text, translate_name, region_name, covered_bases. `sequence_counts` moved
  to `src/common.py` (used by steps 01 and 03). `safe_name` stays in nb04 (nb10 only reads the table column).
- nb04 docstring: the '.' -> '_' renaming is kept from make_lastz_chains v2.0.9 days; whether v3.1.7 / TOGA2 accept
  '.' was not tested. `docs/resources.md` setup row and step 02/03 rows, `project_context.md` plan steps 2-3,
  README, server guide and methods updated.
- Checked: Python syntax, YAML loads, every config key the code reads exists. Not checked: Snakemake dry runs
  (the agent's sandbox could not reach the VM this time; script `tools/dryrun_modes.sh`).

## 2026-12-11 — three settings: S1, S2, S3

- Owner: S1 = TOGA2 with C. siamensis, S2 = TOGA2 with A. mississippiensis (was only an intermediate), S3 = both
  integrated (was called S2). Entries above this date use the old names.
- Code: `SETTINGS` and `setting_folder()` in the Snakefile are the one place that maps settings to folders; steps 08
  and 10 run for all three; integrate output now `07_S3_integrated`; genome roles `reference_S1_S3` /
  `reference_S2_S3`; `08_qc_summary.py` takes `--toga2 SETTING=FOLDER`; notebook 09 labels, figures
  (`09_s3_reference_support`), methods, README, context, guides updated.
- Checked: mock dry run 24 jobs (prepare_proteome_toga2, busco_proteins, omark, ncbi_names x3), generated commands
  point to the right folders; Python syntax. Not run yet.
- Old mock outputs `07_S2_integrated/` and `07_S2_integrate_input.json` are no longer used (not deleted).

## 2026-12-11 — new rules from the owner's feedback

- Added to `RULES.md`, `AGENTS.md` and `HANDOFF.md` (here and in `new-project-template`, which also got a
  `docs/methods.md` skeleton and a README skeleton): self-contained questions with a recommendation; explain first
  when asked a question; correct a wrong stated reason; show options' effect on real data; publication-ready
  `docs/methods.md` with [default]/[custom]/[project] labels; README as a user manual; generic names for compute
  resources in tracked files; one workflow command with named modes; standard tool settings by default; parameter
  values from run records, not help texts.
- Not yet applied: the new generic-names rule to existing files here (server name still in HANDOFF, run guide,
  params.yaml, refs.example.env, Snakefile comments).

## 2026-12-11 — run modes, README rewritten

- `scripts/run_workflow.sh <mock|full> [mode]` (dataset first now); default target `all` in the Snakefile = steps 01,
  04–08, 10. Modes: `no_qc` (without 01, 08), `no_ncbi_naming` (without 10), `no_spliceai_check`; no_* joined by
  commas; a single step (`step06`) still works. Unknown modes stop with a message (Snakemake's own is hidden).
- `no_spliceai_check`: the check before TOGA2 stays an input of `toga2_run` (removing an input would make
  Snakemake rerun TOGA2 when the mode changes), so in that mode it only writes "not checked" (`--skip`, passed as a
  shell global, not a param, for the same reason). The count after TOGA2 is left out of `all`.
- Checked: dry runs of every mode on the mock data (all 20 jobs, no_qc 12, no_ncbi_naming 18, no_spliceai_check 18,
  no_qc,no_ncbi_naming 10, step08 15); unknown mode -> message; `--skip` path run once (test output deleted).
- README rewritten around the one command (no server names); `docs/server_run_guide.md` commands updated.
- Noticed, not changed: `spliceai.check_min_prob` (0.5) is called "TOGA2's default --min_splice_prob" in
  params.yaml and the check script; TOGA2's default is 0.02. Only the check report's count threshold.

## 2026-12-11 — methods.md written in full

- `docs/methods.md` rewritten as a full, publication-style methods text (owner asked): every step, each setting
  labelled [default] / [custom] / [project], a table of deviations from defaults, and references.
  [TO FILL] marks values known only after the full server run.
- Sources: `config/params.yaml`, the workflow rules, TOGA2 2.0.12 help texts and the saved run arguments of the
  mock run (`project_args_*.yaml`), versions read from the images (spliceai 1.3.1, TensorFlow 2.20.0, intronIC 3.0.0,
  miniprot 0.18-r281, HMMER 3.4, LASTZ 1.04.52). Citations checked on PubMed; intronIC, LASTZ, make_lastz_chains,
  miniprot and the TOGA2 preprint still to be added or checked.
- Found while checking: `toga2.py run --help` says the default `--spliceai_correction_mode` is 0, but the code sets 3
  (the developers' recommendation) and our runs used 3 (saved run arguments). No change needed.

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
