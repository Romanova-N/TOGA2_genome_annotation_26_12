"""Step 11, once per finished TOGA2 run made with the unpatched image: add the UTRs of genes split across scaffolds
(workflows/containers/toga2_utr_fragments.patch, checked in notebook 11) without rerunning TOGA2.

TOGA2 deletes its tmp/ folder at the end of a run, so it cannot resume from its 'finalize' step. Instead TOGA2's own
programs are run on the run's final files, the way TOGA2 2.0.12 calls them: the UTR step (utr_projector, patched)
and the GTF conversion. The UCSC BigBed files are not rebuilt (their TOGA2 inputs were in tmp/): they keep the
unpatched UTRs.

Only the pieces of split genes change (owner, 2026-12-27): the patched program also corrects the minus-strand
check of unaligned UTR next to the coding part (patch item 2), which changes some ordinary projections too; those
keep TOGA2's original lines. Within split genes the patched lines are used as they are (item 2 is needed there).

Order; the run folder is changed only if every check passes:
1. keep the unpatched BED with UTRs and GTF in data/interim/<dataset>/11_<setting>_unpatched/ (a rerun keeps them)
2. reproduce: the original UTR step and GTF conversion, run here, must give TOGA2's files exactly
3. patched UTR step; new BED = the original lines of all other projections + the patched lines of split-gene pieces;
   GTF from it; checks: same projections, coding parts identical, all other genes identical
4. replace the two files in the run folder; move step 10's folder of this setting into the kept folder, so that the
   next workflow run rebuilds step 10 from the patched files

Called on Linux with Apptainer (Mac: in the Lima VM; server: inside a SLURM job, docs/server_run_guide.md):
    python scripts/11_patch_utrs.py --dataset full --setting S1 --reference csia_Csi_T2T_1.0
Needs the patched UTR program (scripts/11_build_utr_projector.sh) at data/interim/mock/11_utr_fix/.
"""

import argparse
import shutil
import sys
import traceback
from pathlib import Path

import pandas as pd
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.common import md5_of, start_step_log, write_step_report
from src.nb11_utr_fix import (
    ORIGINAL,
    PATCHED,
    QUERY,
    read_annotation,
    read_lines,
    split_piece_table,
    toga2_gtf,
    utr_step,
)
from src.paths import DATA_INTERIM, DATA_PROCESSED, PROJECT_DIR, TOOLS_DIR, read_optional_refs

KEPT_FILES = ["query_annotation.with_utrs.bed", "query_annotation.gtf.gz"]


def toga2_image() -> Path:
    """The TOGA2 image as the workflow finds it: <images folder>/toga2.sif, or the sandbox folder toga2/."""
    folder = Path(read_optional_refs(["CONTAINER_IMAGES_DIR"]).get("CONTAINER_IMAGES_DIR", TOOLS_DIR / "images"))
    sandbox = folder / "toga2"
    return sandbox if sandbox.is_dir() else folder / "toga2.sif"


def run_settings(run: Path) -> dict:
    """The arguments TOGA2 saved for its newest run in this folder (logs/project_args_*.yaml)."""
    newest = max((run / "logs").glob("project_args_*.yaml"), key=lambda path: path.stat().st_mtime)
    return yaml.safe_load(newest.read_text())["parameters"] | {"file": newest}


def keep_unpatched(run: Path, kept: Path, log) -> str:
    """Copy the unpatched files once (to a temporary folder, renamed when complete); reuse them on reruns."""
    if kept.exists():
        missing = [name for name in KEPT_FILES if not (kept / name).exists()]
        if missing:
            raise RuntimeError(f"{kept} exists but lacks {', '.join(missing)}: check it by hand")
        return f"reused (kept by an earlier run of this script): `{kept}`"
    partial = kept.with_name(kept.name + ".partial")
    shutil.rmtree(partial, ignore_errors=True)
    partial.mkdir(parents=True)
    for name in KEPT_FILES:
        shutil.copy2(run / name, partial / name)
        log.info("kept %s md5 %s", run / name, md5_of(partial / name))
    partial.rename(kept)
    return f"copied to `{kept}`"


def same_lines(a: Path, b: Path) -> bool:
    """Same lines, order ignored (the UTR step writes them in random order)."""
    return read_lines(a) == read_lines(b)


def gtf_gene(line: str) -> str:
    """The gene_id of a GTF line."""
    return line.split('gene_id "', 1)[1].split('"', 1)[0]


def lines_without_split_genes(path: Path, kind: str) -> list[str]:
    """The sorted lines of a BED or GTF without the split genes. BED: the pieces of split genes (their names contain
    '$'). GTF: every line of a gene with such pieces, as its gene line spans all pieces and changes with their UTRs."""
    lines = read_lines(path)
    if kind == "bed":
        return [line for line in lines if "$" not in line]
    split_genes = {gtf_gene(line) for line in lines if "$" in line}
    return [line for line in lines if gtf_gene(line) not in split_genes]


def split_pieces_only(original: Path, patched: Path, out: Path) -> int:
    """Write `out`: the patched program's BED, in its line order (the GTF tool takes a split gene's scaffold from its
    first piece), with the original line for every projection except the pieces of split genes (names with '$').
    Returns how many of those other projections the patched program had changed (not used)."""
    original_lines = {line.split("\t")[3]: line for line in read_lines(original)}
    lines, n_changed = [], 0
    for line in patched.read_text().splitlines():
        name = line.split("\t")[3]
        if "$" not in name:
            n_changed += line != original_lines[name]
            line = original_lines[name]
        lines.append(line)
    out.write_text("".join(line + "\n" for line in lines))
    return n_changed


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dataset", required=True, choices=["mock", "full"])
    parser.add_argument("--setting", required=True, choices=["S1", "S2"])
    parser.add_argument("--reference", required=True, help="genome ID of the setting's reference")
    args = parser.parse_args()

    log, log_path, report_path = start_step_log(f"11_patch_utrs_{args.setting}", args.dataset)
    report = []
    status = "FAILED"
    interim = DATA_INTERIM / args.dataset
    run = interim / f"06_{args.reference}_toga2"
    kept = interim / f"11_{args.setting}_unpatched"
    work = interim / f"11_{args.setting}_utr_patch"
    tables = PROJECT_DIR / "results" / "tables" / args.dataset
    step10 = DATA_PROCESSED / args.dataset / f"10_{args.setting}_ncbi_names"
    try:
        image = toga2_image()
        settings = run_settings(run)
        files = {
            "query_bed": run / "query_annotation.bed",
            "reference_bed": interim / f"04_{args.reference}_toga2_input" / "toga.transcripts.bed",
            "chains": interim / f"05_{args.reference}_vs_{QUERY}.chain.gz",
            "exon_meta": run / "meta" / "exon_meta.tsv.gz",
        }
        if settings["no_utr_annotation"]:
            raise RuntimeError("this TOGA2 run was made without UTRs (--no_utr_annotation): nothing to patch")
        if not PATCHED.exists():
            raise RuntimeError(f"{PATCHED} is missing: run scripts/11_build_utr_projector.sh (or copy it there)")
        log.info("image %s; patched UTR program %s md5 %s", image, PATCHED, md5_of(PATCHED))
        log.info("TOGA2 settings from %s", settings["file"])
        for name, path in files.items():
            log.info("input %s: %s md5 %s", name, path, md5_of(path))

        # 1. keep the unpatched files
        kept_note = keep_unpatched(run, kept, log)

        # 2. reproduce TOGA2's files with the original programs
        shutil.rmtree(work, ignore_errors=True)
        work.mkdir(parents=True)
        project_name = settings["project_name"]
        log.info(utr_step(image, ORIGINAL, files, settings, work / "original.with_utrs.bed"))
        log.info(
            toga2_gtf(
                image, work / "original.with_utrs.bed", run / "query_genes.tsv", project_name, work / "original.gtf.gz"
            )
        )
        reproduced = {
            "original UTR step gives TOGA2's BED with UTRs": same_lines(
                work / "original.with_utrs.bed", kept / "query_annotation.with_utrs.bed"
            ),
            "GTF conversion gives TOGA2's GTF": same_lines(work / "original.gtf.gz", kept / "query_annotation.gtf.gz"),
        }

        # 3. patched UTR step; only its lines of split-gene pieces are used; GTF; the checks
        log.info(utr_step(image, PATCHED, files, settings, work / "patched_program.with_utrs.bed"))
        n_other = split_pieces_only(
            work / "original.with_utrs.bed", work / "patched_program.with_utrs.bed", work / "patched.with_utrs.bed"
        )
        log.info(
            "projections outside split genes changed by the patched program (left as TOGA2 wrote them): %d", n_other
        )
        log.info(
            toga2_gtf(
                image, work / "patched.with_utrs.bed", run / "query_genes.tsv", project_name, work / "patched.gtf.gz"
            )
        )
        before = read_annotation(work / "original.with_utrs.bed")
        after = read_annotation(work / "patched.with_utrs.bed")
        checks = reproduced | {
            "same projections": sorted(before.index) == sorted(after.index),
            "coding part identical in every projection": before["coding"].equals(after["coding"].loc[before.index]),
            "BED lines identical except the pieces of split genes": lines_without_split_genes(
                work / "original.with_utrs.bed", "bed"
            )
            == lines_without_split_genes(work / "patched.with_utrs.bed", "bed"),
            "GTF lines identical except the split genes": lines_without_split_genes(work / "original.gtf.gz", "gtf")
            == lines_without_split_genes(work / "patched.gtf.gz", "gtf"),
        }
        tables.mkdir(parents=True, exist_ok=True)
        check_table = pd.DataFrame({"check": list(checks), "passed": list(checks.values())})
        check_table.to_csv(tables / f"11_{args.setting}_utr_patch_checks.tsv", sep="\t", index=False)
        pieces = split_piece_table(before, after, read_annotation(files["reference_bed"]))
        pieces.to_csv(tables / f"11_{args.setting}_split_pieces.tsv", sep="\t")
        log.info("\n%s", check_table.to_string(index=False))

        report += [
            "## What was done\n",
            (
                f"- TOGA2 run `{run}` (setting {args.setting}); TOGA2 settings from `{settings['file'].name}` "
                f"(UTR exon at most {settings['utr_abs_threshold']} bp and {settings['utr_rel_threshold']}x the "
                "reference one, as in the run)."
            ),
            f"- Unpatched BED with UTRs and GTF {kept_note}.",
            (
                "- TOGA2's original UTR step and GTF conversion rerun here, then the patched UTR step "
                f"(`{PATCHED.name}`, md5 {md5_of(PATCHED)}) and the GTF conversion; files in `{work}`."
            ),
            (
                "- New BED with UTRs: TOGA2's original lines for every projection except the pieces of split genes, "
                "whose lines come from the patched program (UTRs added only to split genes). The patched program "
                f"also changed {n_other} other projections (its minus-strand fix of unaligned UTR next to the coding "
                "part): not used, they keep TOGA2's lines."
            ),
            "\n## Checks\n",
            "| check | passed |",
            "|---|---|",
        ]
        report += [f"| {name} | {passed} |" for name, passed in checks.items()]
        with_utr_before = int((pieces[["before_utr5", "before_utr3"]].sum(axis=1) > 0).sum())
        with_utr_after = int((pieces[["utr5", "utr3"]].sum(axis=1) > 0).sum())
        expected = int(pieces[["expect_utr5", "expect_utr3"]].any(axis=1).sum())
        report += [
            "\n## Split genes\n",
            (
                f"- {len(after)} projections, {int(after['split'].sum())} of them pieces of split genes "
                f"({after.loc[after['split'], 'transcript'].nunique()} transcripts)."
            ),
            (
                f"- Pieces with a UTR: before {with_utr_before}, after {with_utr_after}; expected (reference has one; "
                f"5' on the first piece, 3' on the last): {expected}."
            ),
            (
                f"- Pieces as expected after the patch: {int(pieces['as_expected'].sum())} of {len(pieces)} "
                "(a UTR that does not align is not projected, so fewer than expected can be right)."
            ),
        ]

        if not all(checks.values()):
            report.insert(0, "**Not applied: a check failed.** The run folder and step 10 are unchanged.\n")
            status = "FAILED (checks)"
        else:
            # 4. apply: replace the two files, move step 10's folder aside so the workflow rebuilds it
            shutil.copy2(work / "patched.with_utrs.bed", run / "query_annotation.with_utrs.bed")
            shutil.copy2(work / "patched.gtf.gz", run / "query_annotation.gtf.gz")
            step10_note = "not present (nothing to move)"
            if step10.exists() and (kept / step10.name).exists():
                # a rerun after the workflow rebuilt step 10: the unpatched copy is kept already, this one is derived
                shutil.rmtree(step10)
                step10_note = f"removed (its unpatched version is kept in `{kept / step10.name}`)"
            elif step10.exists():
                shutil.move(step10, kept / step10.name)
                step10_note = f"moved to `{kept / step10.name}`"
            for name in KEPT_FILES:
                log.info("replaced %s md5 %s", run / name, md5_of(run / name))
            report.insert(0, "**Applied.** Next: the workflow run rebuilds step 10 from the patched files.\n")
            report += [
                "\n## Applied\n",
                f"- Replaced in `{run}`: {', '.join(f'`{name}`' for name in KEPT_FILES)}.",
                f"- Step 10 folder `{step10}`: {step10_note}.",
            ]
            status = "OK"
        report += [
            (
                "\n**Caveat**: the UCSC BigBed files (and step 10's copies of them) keep the unpatched UTRs: TOGA2's "
                "inputs for them were in its deleted tmp/ folder."
            ),
            "\n## Output files\n",
            f"- `{tables / f'11_{args.setting}_utr_patch_checks.tsv'}`",
            f"- `{tables / f'11_{args.setting}_split_pieces.tsv'}`",
            f"- `{work}`, `{kept}`",
        ]
    except Exception:
        log.error(traceback.format_exc())
        report.insert(
            0, f"**Failed.** See the full log: `{log_path}` (the run folder changes only in the last step).\n"
        )
    finally:
        write_step_report(report_path, f"11_patch_utrs {args.setting}", args.dataset, status, report)
    if status != "OK":
        sys.exit(1)


if __name__ == "__main__":
    main()
