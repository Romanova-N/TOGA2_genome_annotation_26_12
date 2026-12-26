# TOGA2 issues found in this project

Problems in TOGA2 itself (v2.0.12, tag of 2026-12-03, as built in our image from `workflows/containers/toga2.def`),
collected for a report to the developers (https://github.com/hillerlab/TOGA2/issues). One entry per issue: where it
is, what goes wrong, how it shows, our workaround, status. Examples use the mock data (test data, step 00); results
of the full runs stay out of this file. Line numbers refer to v2.0.12.

Status: none reported yet. Before reporting, check the issue list and the current `develop` branch.

## Bugs

### 1. UTR step: pieces of genes split across scaffolds get no UTRs

- **Where:** `src/rust/src/bin/utr_projector.rs`, line 259 (`comps[chain_field].parse::<u32>()`); same code in
  `develop` (2026-12-21).
- **What:** a projection assembled from several chains is written as pieces named `transcript#gene#9,10$1`, `$2`, ...
  The chain field `9,10$1` cannot be read as a chain number, so every piece is written without UTRs.
- **Shows:** mock S1: 0 of 21 pieces with a UTR, S2: 0 of 19 (notebook 11).
- **Workaround:** patch item 1 (`workflows/containers/toga2_utr_fragments.patch`): each terminal piece is assigned to
  its chain through its exons in `meta/exon_meta.tsv.gz`, and gets the 5'UTR if it holds the first exon, the 3'UTR if
  it holds the last one. Not by the piece number: TOGA2 numbers only the pieces it writes. Coding parts unchanged.

### 2. UTR step: on the minus strand the adjacent UTR needs both terminal exons

- **Where:** `utr_projector.rs`, lines 530–531 (3' side) and 576–577 (5' side).
- **What:** with `--deduce-adjacent-regions` (TOGA2's default) or `--fixed-adjacent-regions`, an unaligned UTR part
  next to the coding sequence is added only if the terminal exon at that end is present. This is checked first with
  the right exon (3': last exon, 5': first exon), then a second time with `match strand { true => <same exon>,
  false => <opposite exon> }`. On the minus strand the second check takes the exon at the other end, so a minus-strand
  projection missing one terminal exon also loses the adjacent UTR at its intact end; on the plus strand it keeps it.
- **Shows:** not on the mock (no such projection); on the full data only minus-strand projections with exactly one
  terminal exon present change when the second check is removed; their UTR only grows, coding unchanged.
- **Workaround:** patch item 2 removes the second check (needed for the pieces of item 1). In this project only the
  pieces of split genes are changed (owner, 2026-12-27); other projections keep TOGA2's output.

### 3. `summary.txt`: wrong numbers at the reference-gene level of the loss summary

- **Where:** the "Gene loss summary statistics" section (`src/python/modules/results_checks.py`,
  `LOSS_SUMMARY_BOILERPLATE`, filled in by the summary code).
- **What:** the reference-gene percentages are divided by the number of projections, not of genes, and "#reference
  genes considered present / lost/missing" repeat the projection-level counts.
- **Shows:** mock S1 (58 reference genes, 145 projections): "#Fully Intact (FI) - 52 (35.862%)" (52/145; 52/58 =
  89.7%) and "#reference genes considered present: 143 (98.621%)" (= the projection line; FI+I+PI+UL = 56 genes).
  The class counts themselves are right. Small typos nearby: "#trancripts considered present",
  "#predicted processed pseudogene/retrogene projections 4:".
- **Workaround:** gene-level values computed from `loss_summary.tsv` (level GENE).

### 4. CESAR2: profile path overflows a 256-byte buffer

- **Where:** `CESAR2.0/src/` (`Params.h`, `PATH_STRING_LENGTH` 256; profile paths built in `Cesar.c` as
  `<CESAR folder>/extra/tables/<clade>/<profile path>`, also for absolute paths).
- **What:** a long profile path exceeds the buffer. In the mock run 2 of 150 alignment batches crashed (SIGTRAP,
  exit 133) with a 177-character profile path (258 bytes in total); the same input ran from a shorter path. On Linux
  the overflow may corrupt memory without a crash.
- **Workaround:** patch in the image: buffer 1,024 bytes, bounded writes (`toga2.def`).
- **Also:** a relative `--cesar_profile_dir` makes every alignment job fail: CESAR reads it relative to its own
  install folder. Compiler warning, not checked further: `Profile__create("acceptor"/"donor")` passes short
  literals to a `char[20]` parameter.

### 5. `toga2.py spliceai -nc` without `--nextflow_exec_script` runs `nextflow None`

- **Where:** `src/python/modules/spliceai_manager.py`, lines 445–461: the Nextflow script is written only if no
  config is given; with `-nc` alone `NF_EXECUTE` stays `None`.
- **What:** no SpliceAI job runs.
- **Workaround:** `-nc` not passed to `toga2.py spliceai` (TOGA2's own local config is used).

### 6. Failure to read the SpliceAI tracks is hidden

- **Where:** `src/python/cesar_preprocess.py`, lines 2094–2115 (`bigWigToWig -bed=/dev/stdin ... | <awk>`).
- **What:** if `bigWigToWig` fails (here: a version without `-bed`), the run goes on without SpliceAI and reports
  nothing. Our first mock runs had 0 of 3,100 splice sites with a SpliceAI probability.
- **Cause on our side:** our first image used conda's bigWigToWig 482 instead of the v489 binary TOGA2 ships.
- **Workaround:** TOGA2's v489 binary kept in the image; checks before TOGA2 (can it read the tracks?) and after it
  (how many sites have a probability), `scripts/06_check_spliceai_tracks.py`.

### 7. Resume of selected alignment batches fails on memory classes without jobs

- **Where:** `--resume_from alignment --selected_alignment_batches` (`toga_main.py`, `_schedule_selected_batches`, from
  line 864 on).
- **What:** the resume opens the job list of every memory class, also of classes that had no jobs and whose list was
  never written, and stops with `FileNotFoundError`. A normal run skips missing lists.
- **Workaround:** mode `resume_toga2_alignment` creates an empty list for each missing class first.

## Design problems

### 8. Absolute paths inside binary files block resuming a moved project

- `tmp/cesar_preprocessing_res/*/exon_storage.hdf5` store the absolute path of the CESAR profiles (millions of
  copies). After the project moved, every resumed alignment batch failed ("Cannot open file"); text files can be
  edited, these cannot. Workaround: the old path bound to the new one in the container (`PREVIOUS_PROJECT_DIR`).

### 9. A finished run cannot be resumed from `finalize`

- `tmp/` is deleted at the end unless `-k` (`--keep_temporary_files`) is given; `finalize` reads
  `tmp/annotation_raw/orthology_classification.tsv`, and the UCSC browser files need further `tmp/` files. So a fix
  in the last steps (e.g. the UTR step) cannot be applied by resuming. Suggestion: keep the inputs of `finalize` and
  `ucsc_report`, or say in the help of `-k` that resuming needs it. Workaround: `scripts/11_patch_utrs.py`.

### 10. Memory of the alignment classes is not shared

- All CESAR memory classes run at the same time, each with its own Nextflow. With a local executor each one plans
  with the whole memory it is given, so together they can ask for far more than the machine has (full S1 run: killed
  out of memory). Not documented. Workaround: a memory total per class in our Nextflow settings.

### 11. Two different U12 acceptor profiles under one name

- `toga2.py prepare-input` writes a profile computed from the reference as `nonCanon_U12_acceptor.tsv`, the name of
  the developers' default profile, which it writes as `equiprobable_acceptor.tsv` (same md5 as the developers' file).
  Easy to use the wrong one. Workaround: `--cesar_non_canon_u12_acceptor .../equiprobable_acceptor.tsv`.

### 12. Help text of `--spliceai_correction_mode` names the wrong default

- `toga2.py`, line 819: the option's default is 3, but the help says "0 - no correction [default ...]"
  (`defaults.py` also lists 0). Saved run arguments show 3.
