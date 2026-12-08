# Metadata

This project has no biological samples; its "samples" are genome assemblies and annotations.
`genomes.tsv` is the only source of what each genome is and how it is used. Code and agents must read roles from
here and never infer them from accessions or file names. All values are public NCBI metadata (queried 2026-12-08).

- `genomes.tsv` — genome sheet (public data only, in git)
- `samples.tsv` — unused template file (single-cell columns); can be deleted

Every column is defined below. Add a column only together with its definition.

| Column | Description | Allowed values / format |
|---|---|---|
| `genome_id` | Stable genome identifier used in all file names | `<species code>_<assembly name>`; species codes in `docs/project_context.md` |
| `species` | Scientific name | as in NCBI Taxonomy |
| `role` | How the genome is used; several roles separated by `;` | `query`, `reference_S1_S2` (reference in both settings), `reference_S2` (reference in setting S2 only), `comparison` (proteome in the quality summary table) |
| `assembly_accession` | NCBI assembly accession with version | `GCA_*` / `GCF_*` |
| `assembly_level` | NCBI assembly level | `Complete Genome`, `Chromosome`, `Scaffold`, `Contig` |
| `annotation` | NCBI annotation name/release used | text |
| `annotation_provider` | Who made the annotation | `NCBI RefSeq`, `this project` |
