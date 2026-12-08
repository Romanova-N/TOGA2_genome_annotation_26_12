# Data

Data files are not in git. This file records where every dataset comes from, so results can be traced to their inputs.

## Folders

- `raw/` — inputs exactly as received or downloaded. Never modified.
- `interim/` — intermediate files from individual steps (`NN_` prefix); can be regenerated
- `processed/` — analysis-ready data (`NN_` prefix)

`scripts/download_data.sh` fills `raw/<genome_id>/` with the NCBI files of the two references (genome, GFF,
proteins) and the comparison annotations (GFF, proteins), on both machines, file names as on NCBI, read-only.
The query assembly is used by many projects and stays in the machine's reference folder (`CRHOM_GENOME_FA` in
`refs.env`); the BUSCO lineage and the OMAmer database go to the folders set in `refs.env`.
Its file table with md5s: `logs/download_data_files.tsv`.

## Dataset registry

Roles of each genome: `metadata/genomes.tsv`. Checksums: every downloaded file is checked against the md5 its
source publishes (NCBI `md5checksums.txt`, BUSCO `file_versions.tsv`, Zenodo); the md5 column is filled from
`logs/download_data_files.tsv` after the download.

| Dataset | Source / accession | Version or date | Location | Checksum (md5) | Access notes |
|---|---|---|---|---|---|
| *C. rhombifer* genome FASTA (query) | NCBI GCA_038503035.1 (ASM3850303v1) | released 2024-04-26; local copy downloaded 2026-11-09 | local: reference folder; server: `refs.env` | TBD | public; NCBI Datasets |
| *C. siamensis* T2T genome FASTA + RefSeq GFF + proteins (reference, S1/S2) | NCBI GCF_062067050.1 (Csi_T2T_1.0), annotation GCF_062067050.1-RS_2026_11 | annotation 2026-11-19 | `data/raw/csia_Csi_T2T_1.0/` (not yet downloaded) | TBD | public; NCBI FTP |
| *A. mississippiensis* genome FASTA + RefSeq GFF + proteins (reference, S2) | NCBI GCF_030867095.1 (rAllMis1), annotation GCF_030867095.1-RS_2023_09 | annotation 2023-09-14 | `data/raw/amis_rAllMis1/` (not yet downloaded) | TBD | public; NCBI FTP |
| RefSeq proteomes of 5 further crocodilian annotations (comparison) | NCBI, accessions in `metadata/genomes.tsv` | see `metadata/genomes.tsv` | `data/raw/<genome_id>/` (not yet downloaded) | TBD | public; NCBI FTP; GFF + proteins (GFF links proteins to genes) |
| FCS-GX database | NCBI FCS (`gxdb`, ~470 GB) | TBD | server only | TBD | public; check if already on the server |
| BUSCO lineage `sauropsida_odb10` | busco-data.ezlab.org | 2024-01-08 (archive md5 9cc70aa59593e937612bef7c27d1edaf) | `$BUSCO_DOWNLOADS_DIR/lineages/`, both machines | see version | public; 389 MB archive |
| OMAmer database for OMArk (`LUCA.h5`) | Zenodo record 20814376 (OMA May 2026 release, published 2026-06-23) | md5 87a322a0a6381a8de0b539d62e277054 (Zenodo) | `$OMAMER_DB`, both machines | see version | public; 9.9 GB |
| Dfam / RepeatMasker libraries (only if step 03 runs) | Dfam | TBD | server only | TBD | public |

Make a checksum with `md5sum file > file.md5` (Linux) or `md5 file` (macOS).

## Test subset

| File | Made from | How (script / notebook) | Size |
|---|---|---|---|
| `data/interim/00_mock_csia_region.fa` + GFF subset (planned) | *C. siamensis* T2T, one region | step 00 script | ~10 Mb |
| `data/interim/00_mock_query.fa` (planned) | *C. rhombifer* scaffolds aligning to that region (minimap2) | step 00 script | ~10 Mb |
| `data/interim/00_mock_amis_region.fa` + GFF subset (planned) | *A. mississippiensis* region with the same genes (shared gene symbols) | step 00 script | ~10–15 Mb |
| `data/interim/00_mock_proteomes/` (planned) | comparison RefSeq proteomes, subset to a few hundred proteins each | step 00 script (seeded) | small |
