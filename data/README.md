# Data

Data files are not in git. This file records where every dataset comes from, so results can be traced to their inputs.

## Folders

- `raw/` — inputs exactly as received or downloaded. Never modified.
- `interim/` — intermediate files from individual steps (`NN_` prefix); can be regenerated
- `processed/` — analysis-ready data (`NN_` prefix)

`scripts/download_data.sh` fills `raw/<genome_id>/` with the NCBI files of the two references (genome, GFF,
proteins) and the comparison annotations (GFF, proteins), on both machines, file names as on NCBI, read-only.
The query assembly is used by many projects and stays in the machine's reference folder (`CRHOM_GENOME_FA` in
`refs.env`); if that file is missing (new machine), the script downloads it to `raw/crhom_ASM3850303v1/` and unpacks
it to that path. NCBI's current file unpacks to the same md5 as the Mac copy (checked 2026-12-08); the BUSCO lineage and the OMAmer database go to the folders set in `refs.env`.
Its file table with md5s: `logs/download_data_files.tsv`.

## Dataset registry

Roles of each genome: `metadata/genomes.tsv`. Checksums: every downloaded file is checked against the md5 its
source publishes (NCBI `md5checksums.txt`, BUSCO `file_versions.tsv`, Zenodo) and made read-only; per-file md5s
are in the table "Downloaded files" below (from `logs/download_data_files.tsv`). On the server, the same files
should give the same md5s.

| Dataset | Source / accession | Version or date | Location | Checksum (md5) | Access notes |
|---|---|---|---|---|---|
| *C. rhombifer* genome FASTA (query) | NCBI GCA_038503035.1 (ASM3850303v1) | released 2024-04-26; local copy downloaded 2026-11-09 | `CRHOM_GENOME_FA` in `refs.env` (shared reference folder) | local copy (uncompressed `assembly.fna`): 6c67f0f498a689bdcfbce605bb18a653 | public; NCBI Datasets |
| *C. siamensis* T2T genome FASTA + RefSeq GFF + proteins (reference, S1/S2) | NCBI GCF_062067050.1 (Csi_T2T_1.0), annotation GCF_062067050.1-RS_2026_11 | annotation 2026-11-19; downloaded 2026-12-08 | `data/raw/csia_Csi_T2T_1.0/` | see Downloaded files | public; NCBI FTP |
| *A. mississippiensis* genome FASTA + RefSeq GFF + proteins (reference, S2) | NCBI GCF_030867095.1 (rAllMis1), annotation GCF_030867095.1-RS_2023_09 | annotation 2023-09-14; downloaded 2026-12-08 | `data/raw/amis_rAllMis1/` | see Downloaded files | public; NCBI FTP |
| RefSeq proteomes of 5 further crocodilian annotations (comparison) | NCBI, accessions in `metadata/genomes.tsv` | see `metadata/genomes.tsv`; downloaded 2026-12-08 | `data/raw/<genome_id>/` | see Downloaded files | public; NCBI FTP; GFF + proteins (GFF links proteins to genes) |
| FCS-GX database | NCBI FCS (`gxdb`, ~470 GB) | – | not needed | – | step 02 not used (2026-12-11): NCBI's FCS-GX report of the query is clean |
| NCBI FCS-GX report of the query | `https://ftp.ncbi.nlm.nih.gov/genomes/all/GCA/038/503/035/GCA_038503035.1_ASM3850303v1/GCA_038503035.1_ASM3850303v1_fcs_report.txt` | run 2023-08-30 | read online, not downloaded | – | no sequence flagged |
| BUSCO lineage `sauropsida_odb10` | busco-data.ezlab.org | 2024-01-08; downloaded 2026-12-08 | `$BUSCO_DOWNLOADS_DIR/lineages/` (archive in `archives/`), both machines | archive 9cc70aa59593e937612bef7c27d1edaf | public; 389 MB archive |
| OMAmer database for OMArk (`LUCA.h5`) | Zenodo record 20814376 (OMA May 2026 release, published 2026-06-23) | downloaded 2026-12-08 | `$OMAMER_DB`, both machines | 87a322a0a6381a8de0b539d62e277054 | public; 9.9 GB |
| NCBI taxonomy dump for OMArk (ete3) | NCBI FTP `pub/taxonomy/taxdump.tar.gz` (always the current version) | mock run on the Mac: downloaded 2026-12-09 | `data/interim/<dataset>/08_omark/download/`; ete3 builds `~/.etetoolkit/taxa.sqlite` from it | 2026-12-09 copy: 565b7b065b2c4b6d916e17da071eb98a (checked against NCBI's `.md5`) | public; ~80 MB; downloaded by workflow rule `omark_taxonomy`, so the server copy will be a newer date |
| Dfam / RepeatMasker libraries (only if step 03 runs) | Dfam | TBD | server only | TBD | public |

Make a checksum with `md5sum file > file.md5` (Linux) or `md5 file` (macOS).

### Downloaded files

Downloaded 2026-12-08 on the Mac by `scripts/download_data.sh` (report `logs/download_data_2026-12-08_1544_report.md`). Folder = `data/raw/<genome_id>/`; `busco` and `omamer` are in the `refs.env` folders.

| genome_id / database | File | Size | md5 |
|---|---|---|---|
| csia_Csi_T2T_1.0 | `GCF_062067050.1_Csi_T2T_1.0_genomic.fna.gz` | 720M | 5514877acc0d47adebd598558189cad8 |
| csia_Csi_T2T_1.0 | `GCF_062067050.1_Csi_T2T_1.0_genomic.gff.gz` | 16M | 936073a747782bd897df5fd415aaaa7f |
| csia_Csi_T2T_1.0 | `GCF_062067050.1_Csi_T2T_1.0_protein.faa.gz` | 9.4M | e0e32e5c9c6a7a1d00410315749e6bd8 |
| csia_Csi_T2T_1.0 | `GCF_062067050.1_Csi_T2T_1.0_assembly_report.txt` | 4.0K | b3e3212aac9f6199f7f7014aea24e6cc |
| csia_Csi_T2T_1.0 | `GCF_062067050.1_Csi_T2T_1.0_assembly_stats.txt` | 28K | 27841dd0b5cf6c9e004326fa74c8becb |
| csia_Csi_T2T_1.0 | `annotation_hashes.txt` | 4.0K | 65a829307d455fa06e2b18a4f979b8fa |
| amis_rAllMis1 | `GCF_030867095.1_rAllMis1_genomic.fna.gz` | 720M | e8919f70643207a8b9caefb0738af09c |
| amis_rAllMis1 | `GCF_030867095.1_rAllMis1_genomic.gff.gz` | 15M | b94232d7e293070929baee71a0c072b7 |
| amis_rAllMis1 | `GCF_030867095.1_rAllMis1_protein.faa.gz` | 12M | d41a37136aa776b3da38d0c9c6d4764b |
| amis_rAllMis1 | `GCF_030867095.1_rAllMis1_assembly_report.txt` | 24K | 573194725a18688d306a93426a9d4b7e |
| amis_rAllMis1 | `GCF_030867095.1_rAllMis1_assembly_stats.txt` | 28K | 5e02b7d81b1b10be943d84ecb009409c |
| amis_rAllMis1 | `annotation_hashes.txt` | 4.0K | be454fb6cb7a0d2195dc89dd47a0cfef |
| csia_ASM5211081v1 | `GCF_052110815.1_ASM5211081v1_genomic.gff.gz` | 14M | 1a8dc6193e890800cfe2c01c014a27f7 |
| csia_ASM5211081v1 | `GCF_052110815.1_ASM5211081v1_protein.faa.gz` | 8.8M | 605a39adfea9f678c4c95522576ce46f |
| csia_ASM5211081v1 | `GCF_052110815.1_ASM5211081v1_assembly_report.txt` | 76K | e2200636eeb1c8cd6b1cc1be87a25e82 |
| csia_ASM5211081v1 | `GCF_052110815.1_ASM5211081v1_assembly_stats.txt` | 28K | aa64084d1363342e0b0d52fafd406fbc |
| csia_ASM5211081v1 | `annotation_hashes.txt` | 4.0K | a8a93822f5922529708c901a982964c5 |
| asin_ASM45574v1 | `GCF_000455745.1_ASM45574v1_genomic.gff.gz` | 15M | 214edd2c43a1b369977b34d30cd7efef |
| asin_ASM45574v1 | `GCF_000455745.1_ASM45574v1_protein.faa.gz` | 10M | ddcbba8c08185e45535ca4845b3fc5fc |
| asin_ASM45574v1 | `GCF_000455745.1_ASM45574v1_assembly_report.txt` | 856K | a25cf8a23cff536ac712dd29e5bf834b |
| asin_ASM45574v1 | `GCF_000455745.1_ASM45574v1_assembly_stats.txt` | 8.0K | 5726de501381bdbc438938018d2497d7 |
| asin_ASM45574v1 | `annotation_hashes.txt` | 4.0K | dc3d89a90efc442cceeba148dbec8aa7 |
| cpor_CroPor_comp1 | `GCF_001723895.1_CroPor_comp1_genomic.gff.gz` | 9.5M | 39756b5b29016477b6b67494975d5e6b |
| cpor_CroPor_comp1 | `GCF_001723895.1_CroPor_comp1_protein.faa.gz` | 6.9M | 10fab5d63f3c7693a5decfe563ef8833 |
| cpor_CroPor_comp1 | `GCF_001723895.1_CroPor_comp1_assembly_report.txt` | 8.0K | f9fb948f64e1f7fb76a5f192eb68522b |
| cpor_CroPor_comp1 | `GCF_001723895.1_CroPor_comp1_assembly_stats.txt` | 8.0K | 539f7f4537842f04102a6caab71fbcc8 |
| cpor_CroPor_comp1 | `annotation_hashes.txt` | 4.0K | b9f1da42000e33c22195238c763fa9a4 |
| ggan_GavGan_comp1 | `GCF_001723915.1_GavGan_comp1_genomic.gff.gz` | 10M | 76ebe3b8ca01ba4a37670afe649ac024 |
| ggan_GavGan_comp1 | `GCF_001723915.1_GavGan_comp1_protein.faa.gz` | 6.8M | 328e9811f2135b9805d7ce180961269e |
| ggan_GavGan_comp1 | `GCF_001723915.1_GavGan_comp1_assembly_report.txt` | 12K | f2a2c67bd92b73f1c8f1769359775e2f |
| ggan_GavGan_comp1 | `GCF_001723915.1_GavGan_comp1_assembly_stats.txt` | 8.0K | 9d69a6dd22cf0d3468dfa1288e38cedf |
| ggan_GavGan_comp1 | `annotation_hashes.txt` | 4.0K | 227d771b130518fac085acd08b7559c4 |
| amis_ASM28112v4 | `GCF_000281125.3_ASM28112v4_genomic.gff.gz` | 14M | c2e603d031483e4c63a019144433fd1b |
| amis_ASM28112v4 | `GCF_000281125.3_ASM28112v4_protein.faa.gz` | 11M | 93d58eee27b64c68ea1376d4cdfd1b89 |
| amis_ASM28112v4 | `GCF_000281125.3_ASM28112v4_assembly_report.txt` | 664K | 48b4172deee06e3fae970e66bc5e4577 |
| amis_ASM28112v4 | `GCF_000281125.3_ASM28112v4_assembly_stats.txt` | 8.0K | 7058119dc208bf548b7da81d317e5e43 |
| amis_ASM28112v4 | `annotation_hashes.txt` | 4.0K | 9569223d9b5614951c675b6822ce3377 |
| busco | `sauropsida_odb10.2024-01-08.tar.gz` | 384M | 9cc70aa59593e937612bef7c27d1edaf |
| omamer | `LUCA.h5` | 9.3G | 87a322a0a6381a8de0b539d62e277054 |

## Test subset

Made by `scripts/00_make_mock_data.py` (step 00) in `data/interim/00_mock/`; full file list with md5s:
`00_mock_files.tsv`. Deterministic: two runs on 2026-12-08 gave identical md5s. Report:
`logs/00_make_mock_data_<time>_report.md`. Rules and cut-offs: `mock` in `config/params.yaml`.

| File (`00_` prefix) | Made from | How | Size |
|---|---|---|---|
| `00_csia_Csi_T2T_1.0_genome.fa` + `_annotation.gff` | *C. siamensis* T2T, `NC_143726.1:180000001-190000000` (10 Mb window with the median protein-coding gene count) | cut out, GFF coordinates shifted | 10 Mb, 58 protein-coding genes |
| `00_crhom_ASM3850303v1_genome.fa` | *C. rhombifer* scaffolds | region aligned to the whole query with minimap2 `-x asm10`; scaffolds with >= 50% of their length aligned at MAPQ >= 20 | 42 scaffolds, 10.1 Mb |
| `00_amis_rAllMis1_genome.fa` + `_annotation.gff` | *A. mississippiensis* `NC_081824.1:182428403-192864194` | stretch holding the region's gene symbols (54/54) + 0.5 Mb flanks | 10.4 Mb, 60 protein-coding genes |
| `00_<genome_id>_sample_proteins.faa` + `_sample_annotation.gff` | each of the 7 comparison RefSeq annotations | 500 random protein-coding genes (seed 42), all isoforms | ~1,000–1,180 proteins each |
