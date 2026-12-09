# Compute resources and runtime estimates

Planning numbers, written 2026-12-08 before any code existed; local mock times measured 2026-12-08/09 are marked
"measured". "Docs" = stated in the tool's documentation (source linked); "estimate" = my judgement.

## Local machine budget

MacBook Pro, Apple M5 Max, 18 cores (6 Super + 12 Performance), 48 GB RAM, ~1.7 TB free disk.

- Project jobs use at most **10 threads and 24 GB RAM** in total (Snakemake `--cores 10 --resources mem_mb=24000`),
  leaving 8 cores and 24 GB for other work. Values live in `config/params.yaml` (`resources.local`).
- Not run locally: FCS-GX (Linux-only build; database 470 GiB, needs 512 GiB RAM).

## Local mock run: estimated wall time

Assumptions: mock query ~10 Mb (10–20 scaffolds); one ~10 Mb region per reference; comparison proteomes subset
to a few hundred proteins each; 10 threads. Confidence is low to moderate; the first run will calibrate it.

| Step | What runs locally | Estimate |
|---|---|---|
| One-time setup (not part of the run) | create conda env; build TOGA2 (if it builds on macOS); download references, BUSCO lineage, OMAmer database | ~1–3 h, mostly download time |
| 00 mock data | region choice, minimap2 of the region vs the whole query, subsetting | **measured: 1.5 min**, peak RAM ~7 GB (minimap2 index of the query) |
| 01 assembly stats + masking check | mock and full (query + both references) | **measured: < 1 min mock, 3 min full** |
| 02 FCS-GX | not run locally; code tested on an example report | – |
| 03 RepeatModeler + RepeatMasker | real run on the mock query | 0.5–3 h |
| 04 reference preparation | `prepare-input`, 2bit files | **measured: < 1 min** |
| 05 LASTZ chains | 2 pairs (query vs each reference region) | **measured: ~9 h** (estimate was far too low): almost all in the fill step, 1,000 jobs × 16 GB request = 3 at a time per reference on 48 GB |
| 06 TOGA2 | SpliceAI on the query, then 2 runs (C. siamensis, A. mississippiensis) | **measured: SpliceAI 6.8 min; each run ~1.5 min** (58–60 reference genes) |
| 07 TOGA2 integrate | – | **measured: < 1 min** |
| 08 QC | BUSCO proteins + genome mode, OMArk, gene stats | **measured:** BUSCO protein mode 2 min per 500 proteins when the Mac was idle, up to 4.7 h while the chain jobs ran in parallel (CPU/RAM contention); BUSCO genome mode 3.3 min; OMArk 1.7 min per proteome (+1.5 min once for the NCBI taxonomy) |
| 09 summary notebook | table + figures | < 5 min |
| **Total run** | without step 03 (measured) | **~10 h**, dominated by step 05; the rest ~30 min on an idle Mac |

TOGA2 builds and runs on macOS (after the CESAR patch, `docs/notes.md` 2026-12-09). Still unknown: the peak RAM of
OMAmer with `LUCA.h5` (not measured; the jobs reserved 20 GB and ran), and RepeatModeler on the mock (not run). The
chain step's fill requests (16 GB each) are what limits the Mac; on the server they run as SLURM jobs.

## Server: recommended resources per tool

| Step / tool | CPUs | RAM | Wall time (full data) | Basis |
|---|---|---|---|---|
| 02 FCS-GX | 48 | 512 GiB, database in `/dev/shm` or on local disk | ~10 min | Docs: "up to 48 CPU cores"; "512 GiB shared memory"; human 3.1 Gb took 6m57s on 48 cores. Without enough RAM, "as much as a 10000x difference". Needs a big-memory node, also for the mock run (the server has one). |
| 03 RepeatModeler 2 | 32 (`-threads 32`), one node | 64–128 GB | 2–5 days | Docs: "> 32GB", authors used "28 cores, 128GB RAM", "> 1-2 days" for a mammalian genome. |
| 03 RepeatMasker | 32 (`-pa 8`: each RMBlast job uses 4 cores) | 16–32 GB (estimate) | 0.5–1 day (estimate) | Docs: `-pa` × 4 cores per RMBlast job. |
| 05 make_lastz_chains (v2.0.9) | head job 2 CPUs / 8 GB; LASTZ jobs as SLURM array, 1 CPU and 2–4 GB each (estimate) | see left | not stated in docs; extrapolated from the local mock timing | Docs give no numbers; runs as SLURM job arrays. |
| 06 TOGA2 (per reference) | 32 on one node (local Nextflow executor) | 64–128 GB (estimate) | not stated; extrapolated from mock | Docs give no numbers; CESAR2 memory grows with gene size. |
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
