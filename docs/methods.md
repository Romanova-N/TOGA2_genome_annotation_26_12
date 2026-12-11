# Methods notes

Points the owner asked to state explicitly in the methods section. Draft wording; one line each, details in
`HANDOFF.md` (decisions) and `docs/notes.md`.

## Annotation

- **Reference isoforms:** all RefSeq protein-coding isoforms whose CDS is at least 0.5 x the longest CDS of their
  gene (`toga2.py prepare-input --relative_length_threshold 0.5`; tool default 0.8). On the full references this
  keeps 99% of the isoforms (0.8: 95%).
- **CESAR splice-site profiles:** built by `prepare-input` from each reference annotation, except for
  non-canonical U12 acceptors, for which the equiprobable profile was used, as the TOGA2 developers do since v2.0.8.
- **S2 (two references):** the single-reference TOGA2 runs with *C. siamensis* and *A. mississippiensis* were
  combined with `toga2.py integrate` (TOGA2 2.0.12). In ties the *C. siamensis* run had priority; query genes were
  built from projections classified as fully intact (FI), intact (I), partially intact (PI) or uncertain loss (UL),
  the tool's default. Input were the runs' annotations with UTRs projected from the reference.

## Annotation quality

- **Proteomes for BUSCO and OMArk:** one protein per gene (the longest), for every annotation. For S1 and S2 only
  projections classified FI, I, PI or UL were used: lost and missing projections can carry stop codons or gaps,
  and RefSeq protein files contain no such genes, so including them would not compare like with like.
- **TOGA2 gene classes:** counted per query gene, as the class of the gene's best projection
  (order FI > I > PI > UL > L > M > PG > PP), for S1 and S2 alike, because `integrate` writes no per-reference-gene
  loss table.
