# Compute resources and runtime estimates

Planning numbers, written 2026-12-08 before any code exists. "Docs" = stated in the tool's documentation (source
linked); "estimate" = my judgement, to be replaced by measured times after the first local mock run.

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
| 04 reference preparation | `prepare-input`, 2bit files | 5–15 min |
| 05 LASTZ chains | 2 pairs (query vs each reference region) | 20–90 min |
| 06 TOGA2 | 2 runs (C. siamensis, A. mississippiensis) | 20–80 min |
| 07 TOGA2 integrate | – | < 10 min |
| 08 QC | BUSCO proteins + genome mode, OMArk, gene stats | 25–90 min |
| 09 summary notebook | table + figures | < 5 min |
| **Total run** | without step 03 / with step 03 | **~1.5–5 h / ~2–8.5 h** |

Main uncertainties: RepeatModeler on a small genome, whether TOGA2 builds and runs on macOS at all, and how much
RAM the OMAmer database needs (not stated in its docs; `LUCA.h5` is 9.9 GB on disk, so it should fit the 24 GB budget).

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
