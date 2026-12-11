"""Functions for notebook 09 (summary table and figures from the step 08 QC table).

Used only by notebooks/09_summary.ipynb.
"""

import pandas as pd

SETTING_LABELS = {
    "S1": "S1: TOGA2, C. siamensis",
    "S2": "S2: TOGA2, A. mississippiensis",
    "S3": "S3: TOGA2, C. siamensis + A. mississippiensis",
}


def annotation_labels(annotations: list[str], genome_sheet: pd.DataFrame) -> dict[str, str]:
    """Readable label for each annotation ID: the TOGA2 settings by name, RefSeq annotations by species + assembly,
    the query assembly row (BUSCO genome mode) as it is.

    Used in: notebooks/09_summary.ipynb
    """
    sheet = genome_sheet.set_index("genome_id")
    labels = {}
    for annotation in annotations:
        if annotation in SETTING_LABELS:
            labels[annotation] = SETTING_LABELS[annotation]
        elif annotation in sheet.index:
            genus, species = sheet.loc[annotation, "species"].split()[:2]
            assembly = annotation.split("_", 1)[1]
            labels[annotation] = f"RefSeq: {genus[0]}. {species} {assembly}"
        else:
            labels[annotation] = annotation
    return labels


def summary_table(qc: pd.DataFrame, labels: dict[str, str]) -> pd.DataFrame:
    """The main numbers per annotation, rounded, with readable labels (the full table stays in step 08's file).

    Used in: notebooks/09_summary.ipynb
    """
    columns = {
        "genes": "genes",
        "busco_C": "BUSCO complete %",
        "busco_D": "BUSCO duplicated %",
        "busco_F": "BUSCO fragmented %",
        "busco_M": "BUSCO missing %",
        "omark_single": "OMArk single %",
        "omark_duplicated": "OMArk duplicated %",
        "omark_missing": "OMArk missing %",
        "omark_consistent": "OMArk consistent %",
        "median_protein_length": "median protein length (aa)",
        "median_coding_exons": "median coding exons",
    }
    present = [column for column in columns if column in qc.columns]
    table = qc.set_index("annotation")[present].rename(columns=columns)
    table.index = [labels.get(name, name) for name in table.index]
    return table.round(1)


def reference_support(by_reference: pd.DataFrame) -> pd.DataFrame:
    """Number of S3 genes per status (annotated / lost / missing) and per supporting reference run.

    Input: toga2.py integrate's query_genes_by_reference.tsv (column gene, then one column per reference with
    '+' or '-'); lost and missing genes carry the prefix 'lost_' / 'missing_' in the gene name.
    Output: one row per status, columns 'both' and one per reference ('<reference> only').

    Used in: notebooks/09_summary.ipynb
    """
    references = [column for column in by_reference.columns if column != "gene"]
    rows = []
    for _, gene in by_reference.iterrows():
        supporting = [reference for reference in references if gene[reference] == "+"]
        support = "both" if len(supporting) == len(references) else ",".join(supporting)
        status = "annotated"
        for prefix in ["lost", "missing"]:
            if gene["gene"].startswith(f"{prefix}_"):
                status = prefix
        rows.append({"status": status, "support": support})
    table = pd.crosstab(pd.DataFrame(rows)["status"], pd.DataFrame(rows)["support"])
    return table.reindex(columns=["both"] + references, fill_value=0)
