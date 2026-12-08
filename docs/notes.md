# Project notes

Dated log of decisions, problems and results. Newest at the top. One short entry per event.
The current summary is in `HANDOFF.md`; this file keeps the history.

Format:

```
## YYYY-MM-DD — step NN
- Decision / finding / problem, in one or two lines
- Reason or evidence (link to notebook, report or paper)
```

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
