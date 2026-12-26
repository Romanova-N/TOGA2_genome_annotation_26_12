#!/usr/bin/env bash
# Restore the full-data results saved on the previous server into this project folder (a fresh git clone on the
# new server; 2026-12-26). Run once, from anywhere:
#     bash scripts/restore_saved_results.sh <folder with the saved files>
# The folder holds the tar files, the S1 chain file and sha256.txt written by the packing script on the previous
# server (docs/server_run_guide.md, "Moving to a new server"). What it does:
#   1. checks every saved file against sha256.txt
#   2. unpacks the tar files into the project folder with their original dates, because Snakemake decides by file
#      dates what to rerun. Left out: Snakemake's records (.snakemake/metadata; they hold the old paths and machine
#      settings, and without a record only the file dates count) and TOGA2's Nextflow settings
#      (06_toga2_nextflow_config), which are rebuilt for this server
#   3. puts the query genome where CRHOM_GENOME_FA in refs.env points, unless a file is there already
#   4. replaces the previous project path in the S1 TOGA2 job files with this folder, so that TOGA2's resume
#      (mode resume_toga2_alignment) finds its inputs and writes into this folder. Text files only: TOGA2's binary
#      exon_storage.hdf5 files keep the previous path, so the report then asks for PREVIOUS_PROJECT_DIR in refs.env
# Not a numbered analysis step: it moves files and computes nothing. Writes a log and a report to logs/.

set -euo pipefail

if [[ $# -ne 1 || ! -f $1/sha256.txt ]]; then
    echo "Usage: bash scripts/restore_saved_results.sh <folder with the saved files and sha256.txt>" >&2
    exit 1
fi
saved=$(cd "$1" && pwd -P)
project_dir=$(cd "$(dirname "$0")/.." && pwd -P)
cd "$project_dir"

stamp=$(date +%Y-%m-%d_%H%M)
mkdir -p logs
log=logs/restore_saved_results_$stamp.log
report=logs/restore_saved_results_${stamp}_report.md
exec > >(tee "$log") 2>&1

status="FAILED (see the log)"
notes=()
write_report() {
    {
        echo "# Restore of saved full-data results ($stamp)"
        echo
        echo "**Status: $status**"
        echo
        echo "- Saved files: \`$saved\`"
        echo "- Project folder: \`$project_dir\`"
        for note in "${notes[@]}"; do
            echo "- $note"
        done
        echo
        echo "Full log: \`$log\`"
    } > "$report"
}
trap write_report EXIT

F=data/interim/full
D=$F/06_csia_Csi_T2T_1.0_toga2
chain=05_csia_Csi_T2T_1.0_vs_crhom_ASM3850303v1.chain.gz
echo "== start $(date)"
echo "saved files: $saved"
echo "project folder: $project_dir"

# never mix restored files with outputs made here
if [[ -e $F ]]; then
    echo "ERROR: $F exists already. Restore only into a fresh clone." >&2
    exit 1
fi
refs_file=${REFS_ENV:-$HOME/refs.env}
query=$({ grep -E '^(export )?CRHOM_GENOME_FA=' "$refs_file" || true; } | tail -1 | cut -d= -f2- | tr -d "\"'")
if [[ -z $query ]]; then
    echo "ERROR: CRHOM_GENOME_FA is not set in $refs_file" >&2
    exit 1
fi

echo "== 1. checksums ($(date +%H:%M))"
(cd "$saved" && sha256sum -c sha256.txt)
notes+=("Checksums: all $(grep -c . "$saved/sha256.txt") saved files match sha256.txt")

echo "== 2. unpacking ($(date +%H:%M))"
for name in 00_raw 04_inputs 05_csia_settings 06_spliceai 06-08_small 06_csia_toga2; do
    echo "-- $name.tar ($(date +%H:%M))"
    # GNU tar keeps the original file dates when unpacking; --skip-old-files: files made here (e.g. logs and
    # results of a mock run) are never replaced
    tar -xf "$saved/$name.tar" --skip-old-files --exclude=.snakemake/metadata --exclude="$F/06_toga2_nextflow_config"
done
cp -p "$saved/$chain" "$F/"
notes+=("Unpacked with original dates: data/raw, step 04 files, S1 chain settings and chain file, SpliceAI tracks,
  steps 07-08 files, logs, results, the S1 TOGA2 folder. Left out: .snakemake/metadata, 06_toga2_nextflow_config")

echo "== 3. query genome ($(date +%H:%M))"
packed_name=$(tar -tf "$saved/00_query_genome.tar")
if [[ $(basename "$query") != "$packed_name" ]]; then
    echo "ERROR: CRHOM_GENOME_FA must end with the saved file name $packed_name (now: $query)" >&2
    exit 1
fi
if [[ -e $query ]]; then
    notes+=("Query genome: a file is already at $query; kept as it is")
else
    mkdir -p "$(dirname "$query")"
    tar -xf "$saved/00_query_genome.tar" -C "$(dirname "$query")"
    notes+=("Query genome: unpacked to $query")
fi
if [[ $query -nt $F/04_crhom_ASM3850303v1.2bit ]]; then
    notes+=("WARNING: the query genome is newer than the step 04 files: Snakemake would rerun step 04 and all
  later steps. Use the saved copy of the genome instead (its date is older)")
fi

echo "== 4. project path in the S1 TOGA2 job files ($(date +%H:%M))"
# the previous project path, from TOGA2's list of alignment job lists (absolute paths)
description=$D/tmp/cesar_alignment_jobs/joblist_description.tsv
old=$(head -n 1 "$description" | cut -f 1 | sed "s|/$D/tmp/cesar_alignment_jobs/.*||")
echo "previous project path: $old"
if [[ $old == "$project_dir" ]]; then
    notes+=("TOGA2 job files: already point to this folder")
else
    # job files, job lists and other small files in tmp; not the alignment results (no paths read from them)
    changed=0
    while IFS= read -r file; do
        sed -i "s|$old|$project_dir|g" "$file"
        changed=$((changed + 1))
    done < <(grep -rlIF --exclude-dir=cesar_alignment_res "$old" "$D/tmp" || true)
    left=$({ grep -rlIF --exclude-dir=cesar_alignment_res "$old" "$D/tmp" || true; } | wc -l)
    notes+=("TOGA2 job files: previous path replaced in $changed files of $D/tmp; files still holding it: $left")
    if [[ $left -ne 0 ]]; then
        echo "ERROR: $left files still hold the previous path" >&2
        exit 1
    fi
    # binary files (TOGA2's exon_storage.hdf5, read by every CESAR alignment job) cannot be edited: the containers
    # must see this folder at the previous path too (workflows/Snakefile, container_binds)
    binary=$({ grep -rlaF --exclude-dir=cesar_alignment_res "$old" "$D/tmp" || true; } | wc -l)
    echo "binary files still holding the previous path: $binary"
    if [[ $binary -ne 0 ]]; then
        notes+=("**Set PREVIOUS_PROJECT_DIR=$old in refs.env before the resume**: $binary binary files of $D/tmp
  (exon_storage.hdf5) keep that path; the containers then see this folder there too")
    fi
fi

status="OK"
notes+=("Next: bash scripts/run_workflow.sh full no_qc,only_s1,resume_toga2_alignment; the dry run should list only
  toga2_nextflow_config, toga2_run, toga2_spliceai_support, ncbi_names and all")
echo "== end $(date)"
