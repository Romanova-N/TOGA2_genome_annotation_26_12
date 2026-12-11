"""Functions for step 08: one protein per gene for every annotation (same rule for all), gene structure statistics,
TOGA2 gene classes, and reading the BUSCO / OMArk results into one table.

Rule for 'one protein per gene' (fixed here, the same for every annotation): the longest protein of each gene;
ties go to the protein whose ID sorts first, so the choice is reproducible.

Used by scripts/08_prepare_proteome.py and scripts/08_qc_summary.py.
"""

import gzip
import json
import re
from pathlib import Path

import pandas as pd

from src.common import read_fasta_records, read_gff


def longest_per_gene(proteins: pd.DataFrame) -> pd.DataFrame:
    """Keep the longest protein of each gene from a table with columns gene, protein_id, sequence.

    Used in: scripts/08_prepare_proteome.py
    """
    table = proteins.assign(length=proteins["sequence"].str.len())
    table = table.sort_values(["gene", "length", "protein_id"], ascending=[True, False, True])
    return table.drop_duplicates("gene").reset_index(drop=True)


def refseq_proteins(protein_fasta: Path, gff_path: Path) -> pd.DataFrame:
    """Proteins of a RefSeq annotation with their gene: columns gene, protein_id, sequence.

    The gene of a protein is the top-level feature (gene) of the CDS lines carrying its protein_id. Proteins without
    a CDS in the GFF are left out (counted in the report by the caller).

    Used in: scripts/08_prepare_proteome.py
    """
    gff = read_gff(gff_path)
    cds = gff[(gff["type"] == "CDS") & gff["protein_id"].notna()]
    gene_of = dict(cds[["protein_id", "root"]].drop_duplicates("protein_id").values)
    records = [
        {"gene": gene_of[name], "protein_id": name, "sequence": sequence.decode()}
        for name, sequence in read_fasta_records(protein_fasta)
        if name in gene_of
    ]
    return pd.DataFrame(records, columns=["gene", "protein_id", "sequence"])


def toga2_proteins(protein_fasta: Path, query_genes: Path) -> pd.DataFrame:
    """Proteins of a TOGA2 annotation with their query gene: columns gene, protein_id, sequence.

    query_genes.tsv lists the projections that make up TOGA2's final query genes; only these are kept.
    Header names in TOGA2's protein.fa.gz may carry extra fields after the projection name (' | ...'); the first
    word is the projection name. Stop codons ('*') at the end are removed; internal ones are kept (counted later).
    A gene split over several query scaffolds is one stitched protein; toga2.py integrate names it
    "<projection>$<n>", so that suffix is removed before matching.

    Used in: scripts/08_prepare_proteome.py
    """
    genes = pd.read_csv(query_genes, sep="\t", dtype=str)
    gene_of = dict(genes[["projection", "query_gene"]].values)
    records = []
    for name, sequence in read_fasta_records(protein_fasta):
        name = re.sub(r"\$\d+$", "", name)
        if name in gene_of:
            text = sequence.decode().replace("-", "").rstrip("*")
            records.append({"gene": gene_of[name], "protein_id": name, "sequence": text})
    return pd.DataFrame(records, columns=["gene", "protein_id", "sequence"])


def write_proteome(proteins: pd.DataFrame, path: Path, line_length: int = 60) -> None:
    """Write proteins as FASTA (header = protein ID).

    Used in: scripts/08_prepare_proteome.py
    """
    with open(path, "w") as handle:
        for protein_id, sequence in zip(proteins["protein_id"], proteins["sequence"]):
            handle.write(f">{protein_id}\n")
            handle.writelines(
                sequence[start : start + line_length] + "\n" for start in range(0, len(sequence), line_length)
            )


def cds_structure_from_bed12(bed_path: Path, names: set[str]) -> pd.DataFrame:
    """CDS length and number of coding exons for the BED12 records named in `names`.

    Columns: protein_id, cds_length, coding_exons. Coding = the part of each block inside thickStart..thickEnd.
    A TOGA2 gene split over several query scaffolds has one BED record per piece ("<projection>$1", "$2", ...);
    the pieces are added up.

    Used in: scripts/08_prepare_proteome.py
    """
    rows = []
    opener = gzip.open if str(bed_path).endswith(".gz") else open
    with opener(bed_path, "rt") as handle:
        for line in handle:
            fields = line.rstrip("\n").split("\t")
            name = re.sub(r"\$\d+$", "", fields[3])
            if len(fields) < 12 or name not in names:
                continue
            start, thick_start, thick_end = int(fields[1]), int(fields[6]), int(fields[7])
            sizes = [int(x) for x in fields[10].strip(",").split(",")]
            offsets = [int(x) for x in fields[11].strip(",").split(",")]
            coding = []
            for size, offset in zip(sizes, offsets):
                block_start, block_end = start + offset, start + offset + size
                overlap = min(block_end, thick_end) - max(block_start, thick_start)
                if overlap > 0:
                    coding.append(overlap)
            rows.append({"protein_id": name, "cds_length": sum(coding), "coding_exons": len(coding)})
    table = pd.DataFrame(rows, columns=["protein_id", "cds_length", "coding_exons"])
    return table.groupby("protein_id", as_index=False)[["cds_length", "coding_exons"]].sum()


def cds_structure_from_gff(gff_path: Path, protein_ids: set[str]) -> pd.DataFrame:
    """CDS length and number of coding exons (CDS lines) for the given protein IDs of a GFF3 annotation.

    Columns: protein_id, cds_length, coding_exons.

    Used in: scripts/08_prepare_proteome.py
    """
    gff = read_gff(gff_path)
    cds = gff[(gff["type"] == "CDS") & gff["protein_id"].isin(protein_ids)].copy()
    cds["length"] = cds["end"] - cds["start"] + 1
    table = cds.groupby("protein_id").agg(cds_length=("length", "sum"), coding_exons=("length", "size"))
    return table.reset_index()


def structure_summary(proteins: pd.DataFrame, structure: pd.DataFrame) -> dict:
    """Gene-level summary of a proteome (one protein per gene) and its CDS structure.

    Used in: scripts/08_prepare_proteome.py
    """
    table = proteins.merge(structure, on="protein_id", how="left")
    lengths = table["sequence"].str.len()
    return {
        "genes": len(table),
        "median_protein_length": float(lengths.median()) if len(table) else None,
        "median_cds_length": float(table["cds_length"].median()) if len(table) else None,
        "median_coding_exons": float(table["coding_exons"].median()) if len(table) else None,
        "single_coding_exon_fraction": float((table["coding_exons"] == 1).mean()) if len(table) else None,
        "proteins_with_internal_stop": int(table["sequence"].str.contains(r"\*", regex=True).sum()),
        "proteins_without_structure": int(table["cds_length"].isna().sum()),
    }


# TOGA2 stores each projection's loss class as the BED colour (TOGA2 cesar_wrapper_constants.py, v2.0.12).
# Grey is used for both "missing" (M) and "partially missing" (PM); TOGA2's integrate also reads it as M.
TOGA2_COLOR_TO_CLASS = {
    "0,0,100": "FI",
    "0,0,200": "I",
    "0,200,255": "PI",
    "255,160,120": "UL",
    "255,50,50": "L",
    "130,130,130": "M",
    "159,129,112": "PG",
    "250,50,200": "PP",
}
# Best first: a query gene gets the class of its best projection
TOGA2_CLASS_ORDER = ["FI", "I", "PI", "UL", "L", "M", "PG", "PP"]


def toga2_projection_classes(annotation_bed: Path) -> pd.DataFrame:
    """TOGA2 loss class of every projection in a TOGA2 BED file, read from the BED colour: columns projection, class.

    A gene split over several query scaffolds is one projection in pieces named "<projection>$1", "$2", ...;
    the suffix is removed. Stops on a colour that is not a known TOGA2 class.

    Used in: toga2_gene_classes, keep_toga2_classes
    """
    bed = pd.read_csv(annotation_bed, sep="\t", header=None, usecols=[3, 8], names=["projection", "color"], dtype=str)
    bed["projection"] = bed["projection"].str.replace(r"\$\d+$", "", regex=True)
    bed = bed.drop_duplicates()
    bed["class"] = bed["color"].map(TOGA2_COLOR_TO_CLASS)
    unknown = bed[bed["class"].isna()]
    if len(unknown) > 0:
        raise ValueError(f"{annotation_bed}: unknown TOGA2 colours {sorted(unknown['color'].unique())}")
    return bed[["projection", "class"]]


def keep_toga2_classes(proteins: pd.DataFrame, annotation_bed: Path, classes: list[str]) -> pd.DataFrame:
    """Keep only proteins whose projection has one of `classes` (e.g. FI, I, PI, UL); adds a column class.

    Lost (L) and missing (M) projections can carry stop codons or gaps; RefSeq protein files have no such genes,
    so they are left out for BUSCO / OMArk. Every protein must have a class in the BED file.

    Used in: scripts/08_prepare_proteome.py
    """
    table = proteins.merge(
        toga2_projection_classes(annotation_bed), left_on="protein_id", right_on="projection", how="left"
    ).drop(columns="projection")
    missing = table[table["class"].isna()]
    if len(missing) > 0:
        raise ValueError(f"{len(missing)} proteins are not in {annotation_bed}, e.g. {missing['protein_id'].iloc[0]}")
    return table[table["class"].isin(classes)]


def toga2_gene_classes(query_genes: Path, annotation_bed: Path) -> dict[str, int]:
    """Number of query genes per TOGA2 loss class (FI, I, PI, UL, L, M, ...) in a final TOGA2 annotation.

    Each query gene (query_genes.tsv) gets the best class among its projections, read from the BED colour.
    Works the same for a single-reference run (S1, S2) and for the output of toga2.py integrate (S3), which has no
    loss_summary.tsv. Every projection in query_genes.tsv must be in the BED file.

    Used in: scripts/08_qc_summary.py
    """
    bed = toga2_projection_classes(annotation_bed)
    genes = pd.read_csv(query_genes, sep="\t", dtype=str)
    genes = genes.merge(bed[["projection", "class"]], on="projection", how="left")
    missing = genes[genes["class"].isna()]
    if len(missing) > 0:
        raise ValueError(
            f"{len(missing)} projections of {query_genes} are not in {annotation_bed}, "
            f"e.g. {missing['projection'].iloc[0]}"
        )
    genes["rank"] = genes["class"].map(TOGA2_CLASS_ORDER.index)
    best = genes.sort_values("rank").drop_duplicates("query_gene")
    counts = best["class"].value_counts()
    return {f"toga2_{status}": int(counts[status]) for status in TOGA2_CLASS_ORDER if status in counts}


def read_busco_summary(json_path: Path) -> dict:
    """BUSCO percentages from its short_summary JSON (C, S, D, F, M, n).

    Used in: scripts/08_qc_summary.py
    """
    results = json.loads(Path(json_path).read_text())["results"]
    keys = {
        "Complete percentage": "C",
        "Single copy percentage": "S",
        "Multi copy percentage": "D",
        "Fragmented percentage": "F",
        "Missing percentage": "M",
        "n_markers": "n",
    }
    return {f"busco_{short}": float(results[key]) for key, short in keys.items() if key in results}


def read_omark_summary(sum_path: Path) -> dict:
    """OMArk completeness (single, duplicated, missing) and consistency (consistent, inconsistent, contaminant,
    unknown) percentages from its .sum file, plus the selected clade and its number of conserved HOGs.

    The .sum file has one count line and one percentage line per block, e.g.
    "S:4.46%,D:0.00%[U:0.00%,E:0.00%],M:95.54%" and "A:96.60%[P:2.60%,F:2.00%],I:2.80%[...],C:0.00%[...],U:0.60%".

    Used in: scripts/08_qc_summary.py
    """
    text = Path(sum_path).read_text()
    values = {}
    clade = re.search(r"^#The selected clade was (.+)$", text, flags=re.MULTILINE)
    if clade:
        values["omark_clade"] = clade.group(1).strip()
    hogs = re.search(r"^#Number of conserved HOGs is: (\d+)", text, flags=re.MULTILINE)
    if hogs:
        values["omark_conserved_hogs"] = int(hogs.group(1))
    patterns = {
        "omark_single": r"^S:([\d.]+)%",
        "omark_duplicated": r"^S:[\d.]+%,D:([\d.]+)%",
        "omark_missing": r"^S:.*M:([\d.]+)%",
        "omark_consistent": r"^A:([\d.]+)%",
        "omark_inconsistent": r"^A:.*?I:([\d.]+)%",
        "omark_contaminant": r"^A:.*?C:([\d.]+)%",
        "omark_unknown": r"^A:.*?U:([\d.]+)%$",
    }
    for name, pattern in patterns.items():
        match = re.search(pattern, text, flags=re.MULTILINE)
        if match is None:
            raise ValueError(f"OMArk summary {sum_path}: value {name} not found; has the .sum format changed?")
        values[name] = float(match.group(1))
    return values
