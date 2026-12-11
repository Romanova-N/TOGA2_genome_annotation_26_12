"""Functions for step 10: final annotation files with the query's NCBI sequence names.

Step 04 gives every genome tool-safe sequence names ('.' -> '_', e.g. JAVSML010024622.1 -> JAVSML010024622_1) and
writes a table of both names. Step 10 puts the NCBI names back into the TOGA2 files that contain query sequence names.

Used only by scripts/10_ncbi_names.py.
"""

import gzip
import re
import subprocess
from pathlib import Path

import pandas as pd

# UCSC BigBed files: TOGA2 2.0.12 builds them with these bedToBigBed options and autoSql schemas (toga_main.py,
# make_ucsc_report.py, integrate.py); the schemas are in the TOGA2 image, so the BigBed functions run inside it.
TOGA2_SUPPLY = Path("/opt/TOGA2/supply")
BIGBED_OPTIONS = {
    "annotation": ["-type=bed12+26", "-tab", "-extraIndex=name", f"-as={TOGA2_SUPPLY / 'bb_schema_toga2.as'}"],
    "decorator": ["-type=bed12+", f"-as={TOGA2_SUPPLY / 'decoration.as'}"],
}
# A word in a BigBed text field: query sequence names appear inside other fields too (e.g. "JAVSML010023267_1:79522-
# 79523" in the query region, the HTML exon alignment and the decorator's item names)
WORD = re.compile(r"([A-Za-z0-9_.]+)")


def read_name_table(path: Path) -> dict[str, str]:
    """Read a step 04 name table (columns original_name, safe_name) into {safe_name: original_name}.

    Stops if a safe name appears twice (the translation would be ambiguous).

    Used in: scripts/10_ncbi_names.py
    """
    table = pd.read_csv(path, sep="\t", dtype=str)
    if table["safe_name"].duplicated().any():
        raise ValueError(f"{path}: a safe name appears more than once")
    return dict(zip(table["safe_name"], table["original_name"]))


def open_text(path: Path, mode: str):
    """Open a plain or gzipped (.gz) text file.

    Used in: scripts/10_ncbi_names.py, translate_file
    """
    if str(path).endswith(".gz"):
        return gzip.open(path, mode + "t")
    return open(path, mode)


def translate_name(field: str, names: dict[str, str]) -> tuple[str, list[str]]:
    """Translate one sequence-name field with `names`. TOGA2 writes two names joined by '_' (start and end sequence)
    for mutations that span exons (inactivating_mutations.tsv, BIG_DEL); such a field is translated part by part.
    Stops if the field is no known name and cannot be split into exactly two known names in exactly one way.
    Returns the translated field and the names it contains.

    Used in: translate_file, translate_bigbed_lines
    """
    if field in names:
        return names[field], [field]
    splits = [
        (field[:i], field[i + 1 :])
        for i, character in enumerate(field)
        if character == "_" and field[:i] in names and field[i + 1 :] in names
    ]
    if len(splits) != 1:
        raise ValueError(f"sequence '{field}' is not in the name table")
    first, second = splits[0]
    return f"{names[first]}_{names[second]}", [first, second]


def translate_file(path_in: Path, path_out: Path, kind: str, names: dict[str, str]) -> dict[str, int]:
    """Copy a TOGA2 output file, replacing the query sequence name column with the NCBI names.

    kind: 'bed' or 'gtf' (name in column 1; '#' lines copied as they are) or 'tsv_chrom' (tab-separated table with a
    header line; name in the column called 'chrom'). Every name in that column must be in `names` (safe -> NCBI),
    or two of them joined by '_' (see translate_name); otherwise the function stops (and the step fails).
    Returns counts: lines, lines with a name translated, distinct sequences.

    Used in: scripts/10_ncbi_names.py
    """
    n_lines = 0
    n_changed = 0
    sequences = set()
    column = 0
    with open_text(path_in, "r") as source, open_text(path_out, "w") as target:
        for line_number, line in enumerate(source, start=1):
            if kind == "tsv_chrom" and line_number == 1:
                column = line.rstrip("\n").split("\t").index("chrom")
                target.write(line)
                continue
            if line.startswith("#") or not line.strip():
                target.write(line)
                continue
            fields = line.rstrip("\n").split("\t")
            safe = fields[column]
            try:
                fields[column], parts = translate_name(safe, names)
            except ValueError as error:
                raise ValueError(f"{path_in}, line {line_number}: {error}") from None
            target.write("\t".join(fields) + "\n")
            n_lines += 1
            n_changed += fields[column] != safe
            sequences.update(parts)
    return {"lines": n_lines, "lines_translated": n_changed, "sequences": len(sequences)}


def translate_words(text: str, names: dict[str, str]) -> tuple[str, int]:
    """Replace every word of `text` (letters, digits, '_' and '.') that is a key of `names`; other words stay.
    Returns the new text and the number of words replaced by a different name.

    Used in: translate_bigbed_lines
    """
    parts = WORD.split(text)
    n_replaced = 0
    # with a capturing group, re.split puts the words at the odd positions
    for i in range(1, len(parts), 2):
        if parts[i] in names:
            n_replaced += names[parts[i]] != parts[i]
            parts[i] = names[parts[i]]
    return "".join(parts), n_replaced


def translate_bigbed_lines(lines: list[str], names: dict[str, str]) -> tuple[list[str], int]:
    """Translate the BED text of a TOGA2 BigBed file: column 1 must be a known sequence name (else the function
    stops); in the other columns every word that is a sequence name is replaced. Lines are sorted by sequence and
    start, as bedToBigBed needs. Returns the lines and the number of names replaced outside column 1.

    Used in: rebuild_bigbed
    """
    translated = []
    n_other = 0
    for line_number, line in enumerate(lines, start=1):
        fields = line.split("\t")
        try:
            fields[0], _ = translate_name(fields[0], names)
        except ValueError as error:
            raise ValueError(f"BigBed line {line_number}: {error}") from None
        rest, n_replaced = translate_words("\t".join(fields[1:]), names)
        translated.append(f"{fields[0]}\t{rest}")
        n_other += n_replaced
    translated.sort(key=lambda line: (line.split("\t", 1)[0], int(line.split("\t", 2)[1])))
    return translated, n_other


def read_bigbed(path: Path) -> list[str]:
    """BED text lines of a BigBed file (UCSC bigBedToBed, in the TOGA2 image).

    Used in: rebuild_bigbed
    """
    result = subprocess.run(["bigBedToBed", str(path), "stdout"], check=True, capture_output=True, text=True)
    return [line for line in result.stdout.split("\n") if line]


def rebuild_bigbed(bb_in: Path, bb_out: Path, kind: str, names: dict[str, str], chrom_sizes: Path) -> dict[str, int]:
    """Copy a TOGA2 UCSC BigBed file with the NCBI sequence names (kind 'annotation' or 'decorator').

    `chrom_sizes` must already use the NCBI names. Check: the new file, read back and translated back with the
    reversed table, must hold exactly the lines of TOGA2's file. Returns counts: records, names replaced outside
    column 1.

    Used in: scripts/10_ncbi_names.py
    """
    original = read_bigbed(bb_in)
    translated, n_other = translate_bigbed_lines(original, names)
    bed_text = bb_out.with_suffix(".bed.tmp")
    bed_text.write_text("".join(line + "\n" for line in translated))
    command = ["bedToBigBed", *BIGBED_OPTIONS[kind], str(bed_text), str(chrom_sizes), str(bb_out)]
    subprocess.run(command, check=True, capture_output=True, text=True)
    bed_text.unlink()
    reverse = {original_name: safe for safe, original_name in names.items()}
    round_trip, _ = translate_bigbed_lines(read_bigbed(bb_out), reverse)
    if sorted(round_trip) != sorted(original):
        raise RuntimeError(f"{bb_out}: translating back does not give TOGA2's file {bb_in}")
    return {"records": len(original), "names_in_other_columns": n_other}
