# Data

Data files are not in git. This file records where every dataset comes from, so results can be traced to their inputs.

## Folders

- `raw/` — inputs exactly as received or downloaded. Never modified.
- `interim/` — intermediate files from individual steps (`NN_` prefix); can be regenerated
- `processed/` — analysis-ready data (`NN_` prefix)

On a laptop, these folders contain only the small test subset.
Large shared genomes stay in the machine's reference folder and are reached via the variables in
`config/refs.example.env`, not copied into `data/raw/`.

## Dataset registry

Roles of each genome: `metadata/genomes.tsv`. Server locations are machine-specific and kept in `refs.env`
(not in git); checksums are filled in when the files are downloaded on the server.

| Dataset | Source / accession | Version or date | Location | Checksum (md5) | Access notes |
|---|---|---|---|---|---|
| *C. rhombifer* genome FASTA (query) | NCBI GCA_038503035.1 (ASM3850303v1) | released 2024-04-26; local copy downloaded 2026-11-09 | local: reference folder; server: `refs.env` | TBD | public; NCBI Datasets |
| *C. siamensis* T2T genome FASTA + RefSeq GFF + proteins (reference, S1/S2) | NCBI GCF_062067050.1 (Csi_T2T_1.0), annotation GCF_062067050.1-RS_2026_11 | annotation 2026-11-19 | not yet downloaded | TBD | public; NCBI Datasets |
| *A. mississippiensis* genome FASTA + RefSeq GFF + proteins (reference, S2) | NCBI GCF_030867095.1 (rAllMis1), annotation GCF_030867095.1-RS_2023_09 | annotation 2023-09-14 | not yet downloaded | TBD | public; NCBI Datasets |
| RefSeq proteomes of 5 further crocodilian annotations (comparison) | NCBI, accessions in `metadata/genomes.tsv` | see `metadata/genomes.tsv` | not yet downloaded | TBD | public; proteins only |
| FCS-GX database | NCBI FCS (`gxdb`, ~470 GB) | TBD | server only | TBD | public; check if already on the server |
| BUSCO lineage `sauropsida_odb10` | BUSCO downloads | TBD | server only | TBD | public |
| OMAmer database for OMArk (e.g. `LUCA.h5`) | OMA browser | TBD | server only | TBD | public |
| Dfam / RepeatMasker libraries (only if step 03 runs) | Dfam | TBD | server only | TBD | public |

Make a checksum with `md5sum file > file.md5` (Linux) or `md5 file` (macOS).

## Test subset

| File | Made from | How (script / notebook) | Size |
|---|---|---|---|
| `data/interim/00_mock_csia_region.fa` + GFF subset (planned) | *C. siamensis* T2T, one region | step 00 script | ~10 Mb |
| `data/interim/00_mock_query.fa` (planned) | *C. rhombifer* scaffolds aligning to that region (minimap2) | step 00 script | ~10 Mb |
| `data/interim/00_mock_amis_region.fa` + GFF subset (planned) | *A. mississippiensis* region with the same genes (shared gene symbols) | step 00 script | ~10–15 Mb |
| `data/interim/00_mock_proteomes/` (planned) | comparison RefSeq proteomes, subset to a few hundred proteins each | step 00 script (seeded) | small |
