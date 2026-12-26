# Compute resources and runtime estimates

Planning numbers, written 2026-12-08 before any code existed; local mock times measured 2026-12-08/09 are marked
"measured". "Docs" = stated in the tool's documentation (source linked); "estimate" = my judgement.
Since 2026-12-09 the tools run in amd64 containers; on the Mac inside the Lima VM through Rosetta. Steps 04–08 and
10 were measured in the VM on 2026-12-09 ("measured, VM"); steps 00–01 are from the old conda setup.

## Local machine budget

MacBook Pro, Apple M5 Max, 18 cores (6 Super + 12 Performance), 48 GB RAM, ~1.7 TB free disk.

- Project jobs use at most **10 threads and 24 GB RAM** in total (Snakemake `--cores 10 --resources mem_mb=24000`),
  leaving 8 cores and 24 GB for other work; the Lima VM itself has 10 CPUs / 24 GB. Values live in `config/params.yaml` (`resources.local`).
- Not run locally: FCS-GX (Linux-only build; database 470 GiB, needs 512 GiB RAM).

## Local mock run: estimated wall time

Assumptions: mock query ~10 Mb (10–20 scaffolds); one ~10 Mb region per reference; comparison proteomes subset
to a few hundred proteins each; 10 threads. Confidence is low to moderate; the first run will calibrate it.

| Step | What runs locally | Estimate |
|---|---|---|
| One-time setup (not part of the run) | create the Lima VM and the conda env `croc_toga2`; `scripts/fetch_containers.sh` (pull the images, build the TOGA2 image, clone make_lastz_chains, run both tools' test data); download references, BUSCO lineage, OMAmer database | not timed (2026-12-09: several attempts in one afternoon); downloads dominate |
| 00 mock data | region choice, minimap2 of the region vs the whole query, subsetting | **measured: 1.5 min**, peak RAM ~7 GB (minimap2 index of the query) |
| 01 assembly stats + masking check | mock and full (query + both references) | **measured: < 1 min mock, 3 min full** |
| 02 FCS-GX (optional, mode `with_fcs`) | not run locally; code tested on an example report | – |
| 03 RepeatModeler + RepeatMasker (optional, mode `with_repeat_masking`) | not run so far; would run on the mock query | 0.5–3 h (estimate) |
| 04 reference preparation | `prepare-input`, 2bit files | **measured, VM: < 1 min** |
| 05 LASTZ chains | 2 pairs (query vs each reference region) | **measured, VM: 21 min per reference, both in parallel** (make_lastz_chains v3.1.7). The old conda run (v2.0.9) took ~9 h, almost all in its fill step |
| 06 TOGA2 | SpliceAI on the query, then 2 runs (C. siamensis, A. mississippiensis) | **measured, VM: SpliceAI 37 min (8 jobs); each TOGA2 run 2.8 min**, now with SpliceAI data and PRANK/IQ-TREE available (no gene-tree job was needed on the mock). Old conda run: SpliceAI 6.8 min (native arm64) |
| 07 TOGA2 integrate | – | **measured, VM: < 1 min** |
| 08 QC | BUSCO proteins + genome mode, OMArk, gene stats | **measured, VM:** BUSCO protein mode 1.5–2.3 min per proteome; BUSCO genome mode 3.1 min; OMArk 1.8 min per proteome (+1.1 min once for the NCBI taxonomy). One hmmsearch crashed once under Rosetta (not reproducible; `docs/notes.md`). Old conda run: BUSCO protein mode up to 4.7 h while chain jobs ran in parallel |
| 09 summary notebook | table + figures | < 5 min |
| 10 NCBI names | S1, S2, S3 final files | **measured, VM: < 1 min** |
| **Total run** | steps 04–08 + 10, SpliceAI done before (measured, VM) | **~63 min** (chains 23 min, then 39 min, all jobs one after another at 10 threads); + 37 min SpliceAI. Rerun 2026-12-11 without chains and SpliceAI (steps 01, 04, 06–08, 10; 22 jobs): **17 min** |

Still unknown: the peak RAM of
OMAmer with `LUCA.h5` (not measured; the jobs reserved 20 GB and ran), and RepeatModeler on the mock (not run; step 03
is not used).

## Server: recommended resources per tool

| Step / tool | CPUs | RAM | Wall time (full data) | Basis |
|---|---|---|---|---|
| 02 FCS-GX | 48 | 512 GiB, database in `/dev/shm` or on local disk | ~10 min | Docs: "up to 48 CPU cores"; "512 GiB shared memory"; human 3.1 Gb took 6m57s on 48 cores. Without enough RAM, "as much as a 10000x difference". Needs a big-memory node, also for the mock run (the server has one). |
| 03 RepeatModeler 2 | 32 (`-threads 32`), one node | 64–128 GB | 2–5 days | Docs: "> 32GB", authors used "28 cores, 128GB RAM", "> 1-2 days" for a mammalian genome. |
| 03 RepeatMasker | 32 (`-pa 8`: each RMBlast job uses 4 cores) | 16–32 GB (estimate) | 0.5–1 day (estimate) | Docs: `-pa` × 4 cores per RMBlast job. |
| 05 make_lastz_chains (v3.1.7) | one whole node per reference: 256 on the current server (128 on the previous one; local Nextflow executor in the job; tasks 1–16 CPUs, capped by `chains.task_limits_full`) | 700 GB (previous server 220 GB); per task as set in `chains.task_resources` (LASTZ 1.6 GB, so one per CPU) | C. siamensis: 8,020 LASTZ tasks (20 reference parts x 401 query bundles), ~1,300–2,100 CPU-h, i.e. ~6–9 h of LASTZ on 256 CPUs (estimate from 70 measured tasks, 2026-12-16), then the chaining steps (not measured); attempts of up to 72 h that Snakemake resubmits; each resumes (`-resume`) | Measured (full run 2026-12-14): LASTZ peak 0.3–1.2 GB, grows with the reference chunk; time ≈ 0.014 min x reference Mb x query Mb. With the pipeline's 24 GB / 30 min only 9 tasks ran at once and 199 of 214 were killed in 12 h. Its SLURM mode (job arrays of 500) exceeded the server's per-user job limit on the mock (2026-12-12). |
| 06 TOGA2 (per reference) and SpliceAI | one whole node: 256 (128 on the previous server; local Nextflow executor in the container) | 700 GB (previous server 220 GB); CESAR alignment memory split between its memory classes (`toga2.alignment_class_mem_gb_full`) | ≤ 24 h each (estimate). S1 on the previous server: preprocessing ~4 h, alignment > 12 h, stopped out of memory (2026-12-26) | Docs give no numbers; CESAR2 memory grows with gene size. SpliceAI, measured (full run 2026-12-12, 12 GB per job): 9.6 h = 3 min preparation + 7.8 h predictions (18 jobs at once, ~36 of 128 CPUs busy: 282 CPU-h) + 1.7 h aggregation (TOGA2, one CPU); ~3.4 GB per job. Now 4 GB per job → 55 at once, ~110 CPUs: predictions ~2.6 h, step ~4.5–5.5 h (estimate). |
| 08 BUSCO, protein mode | 16 | 16 GB (estimate) | < 1 h per proteome (estimate) | Docs: `-c` threads, default 1. |
| 08 BUSCO, genome mode (miniprot) | 32 | 64 GB (estimate) | several hours (estimate) | Docs: miniprot is the default eukaryote predictor since v5.7.0. |
| 08 OMArk / OMAmer | 16 (`omamer search -t 16`) | not stated; LUCA.h5 is 9.9 GB, request ≥ 16 GB | < 30 min per proteome | Docs: omamer search "<15 min" and OMArk "<10 min" for the human proteome. |

Sources: [FCS-GX quickstart](https://github.com/ncbi/fcs/wiki/FCS-GX-quickstart),
[FCS-GX troubleshooting](https://github.com/ncbi/fcs/wiki/FCS-GX-troubleshooting),
[RepeatModeler](https://github.com/Dfam-consortium/RepeatModeler),
[RepeatMasker help](https://github.com/Dfam-consortium/RepeatMasker/blob/master/repeatmasker.help),
[make_lastz_chains](https://github.com/hillerlab/make_lastz_chains), [TOGA2](https://github.com/hillerlab/TOGA2),
[BUSCO user guide](https://busco.ezlab.org/busco_userguide.html), [OMArk](https://github.com/DessimozLab/OMArk),
[OMAmer](https://github.com/DessimozLab/omamer).
