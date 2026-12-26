#!/usr/bin/env bash
# Start the Snakemake workflow. For the full data it first lists the heavy jobs that would run (SpliceAI, LASTZ
# chains, TOGA2 runs; FCS-GX and repeat masking in modes with_fcs / with_repeat_masking), with rough resource
# needs, and asks y/N.
# Only after "y" are they allowed (the workflow refuses them otherwise; owner, 2026-12-08).
#
# Usage (project folder, croc_toga2 environment active):
#   bash scripts/run_workflow.sh <mock|full> [mode] [snakemake options]
# mode (default all; see workflows/Snakefile):
#   all                  steps 01, 04-08, 10
#   no_qc                without steps 01 and 08 (assembly statistics; BUSCO, OMArk, QC table)
#   no_ncbi_naming       without step 10 (final files with the query's NCBI sequence names)
#   no_spliceai_check    without the two SpliceAI checks of step 06
#   only_s1              only setting S1 (C. siamensis): no alligator run, no S2/S3; QC table with S1 and the comparisons
#   with_fcs             adds step 02, FCS-GX contamination screen (report only; server with 512 GiB RAM)
#   with_repeat_masking  adds step 03, RepeatModeler + RepeatMasker; steps 04-10 then use the new masking
#   resume_toga2_alignment  after TOGA2 stopped on failed alignment batches: rerun only those (same inputs only)
#   several modes joined by commas, e.g. no_qc,no_ncbi_naming or with_fcs,with_repeat_masking
#   advanced: a single step (step01 ... step10, step08_comparisons) or an output file instead of a mode
#   (step01 alone = the masking check to decide on with_repeat_masking)
# e.g. bash scripts/run_workflow.sh mock
#      bash scripts/run_workflow.sh full no_qc -n        (-n = dry run: only list the jobs)
#      bash scripts/run_workflow.sh full no_qc,only_s1
#      bash scripts/run_workflow.sh full no_qc,only_s1,resume_toga2_alignment
# Runs on Linux with Apptainer: on the Mac inside the Lima VM ('limactl shell apptainer'), on the server directly
# (load an Apptainer module first if the server has one). Tools run in containers (fetch them once:
# scripts/fetch_containers.sh).
# Profile: workflows/profiles/slurm where SLURM is installed (sbatch found), otherwise workflows/profiles/local;
# PROFILE=<folder> overrides. Full data without SLURM (the Mac VM) is refused: full runs happen on the server only.
# On the server, run it inside tmux or screen: Snakemake must keep running while its SLURM jobs run (days).
# The answer is read from the terminal: without one (e.g. inside sbatch) the heavy jobs are not started.

set -euo pipefail

if [[ $# -lt 1 || $1 == -h || $1 == --help ]]; then
    sed -n '2,31p' "$0"
    exit 1
fi
dataset=$1
shift
# second word: a mode (target 'all'), or a single step (e.g. step06, step08_comparisons) / output file as the target;
# options start with '-'
mode=all
target=all
if [[ $# -gt 0 && $1 != -* ]]; then
    if [[ $1 =~ ^step[0-9]+(_[a-z_]+)?$ || $1 == */* ]]; then
        target=$1
    else
        mode=$1
    fi
    shift
fi
# same list as MODES in workflows/Snakefile (checked here too: Snakemake's own message is hidden in the dry run)
for part in ${mode//,/ }; do
    case $part in
        all | no_qc | no_ncbi_naming | no_spliceai_check | only_s1 | with_fcs | with_repeat_masking | \
            resume_toga2_alignment) ;;
        *)
            echo "Unknown mode '$part': use all, no_qc, no_ncbi_naming, no_spliceai_check, only_s1, with_fcs," \
                "with_repeat_masking, resume_toga2_alignment (several joined by commas), or a single step such as" \
                "step06." >&2
            exit 1
            ;;
    esac
done
if [[ $dataset != mock && $dataset != full ]]; then
    echo "dataset must be mock or full, not '$dataset'" >&2
    exit 1
fi
if [[ $(uname) == Darwin ]]; then
    echo "Run this inside the Linux VM: limactl shell apptainer (see docs/server_run_guide.md)." >&2
    exit 1
fi
if ! command -v apptainer > /dev/null; then
    echo "apptainer not found (on servers with modules: load the apptainer module first)." >&2
    exit 1
fi
if [[ $dataset == full ]] && ! command -v sbatch > /dev/null; then
    echo "Full-data runs happen on the server only (no SLURM here)." >&2
    exit 1
fi

project_dir=$(cd "$(dirname "$0")/.." && pwd)
cd "$project_dir"
if [[ -n ${PROFILE:-} ]]; then
    profile=$PROFILE
elif command -v sbatch > /dev/null; then
    profile=workflows/profiles/slurm
else
    profile=workflows/profiles/local
fi

# SLURM project account from refs.env (SLURM_ACCOUNT), passed to every sbatch call as SBATCH_ACCOUNT. Snakemake's
# own account guess fails on the server ('sacct: invalid option'), and jobs without an account are refused there.
refs_file="${REFS_ENV:-$HOME/refs.env}"
if [[ -z ${SBATCH_ACCOUNT:-} && -f $refs_file ]]; then
    account=$({ grep -E '^(export )?SLURM_ACCOUNT=' "$refs_file" || true; } | tail -1 | cut -d= -f2- | tr -d "\"'")
    if [[ -n $account ]]; then
        export SBATCH_ACCOUNT=$account
    fi
fi

# heavy rules: the list in the Snakefile (one source)
heavy_rules=$(grep '^HEAVY_RULES' workflows/Snakefile | grep -o '"[a-z0-9_]*"' | tr -d '"' | tr '\n' ' ')

# rough needs per heavy job on the full data (docs/resources.md)
describe() {
    case $1 in
        fcs_gx) echo "FCS-GX: 48 CPUs, 512 GiB RAM node (partition server.partition_memory), ~10 min-1 h" ;;
        repeatmodeler) echo "RepeatModeler: 32 CPUs, 64-128 GB, 2-5 days" ;;
        repeatmasker) echo "RepeatMasker: 32 CPUs, 16-32 GB, 0.5-1 day" ;;
        toga2_spliceai) echo "SpliceAI (TOGA2): one whole-node SLURM job (500 chunks x 4 GB inside), up to 24 h" ;;
        make_lastz_chains) echo "LASTZ chains: one whole-node SLURM job per reference, attempts resubmitted until done, 1-4 days" ;;
        toga2_run) echo "TOGA2 run: one whole-node SLURM job per reference, up to 24 h" ;;
        *) echo "$1" ;;
    esac
}

echo "== Dry run: target $target, mode $mode, $dataset data, profile $profile"
plan=$(snakemake -s workflows/Snakefile --profile "$profile" "$target" "$@" -n --quiet rules --config "dataset=$dataset" "mode=$mode")
# the job table (Snakemake prints it more than once: keep the first)
jobs=$(echo "$plan" | awk '/^Job stats/ {inside = 1} inside {print} inside && /^total/ {exit}')
echo "$jobs"

heavy_found=""
while read -r rule count; do
    for heavy in $heavy_rules; do
        if [[ $rule == "$heavy" ]]; then
            heavy_found+="  $count x $(describe "$rule")"$'\n'
        fi
    done
done < <(echo "$jobs" | grep -E '^[a-z0-9_]+ +[0-9]+$' || true)

confirm=""
if [[ $dataset == full && -n $heavy_found ]]; then
    echo
    echo "== Heavy jobs on the full data:"
    printf '%s' "$heavy_found"
    answer=""
    if { : < /dev/tty; } 2> /dev/null; then
        read -r -p "Start these heavy jobs? [y/N] " answer < /dev/tty || answer=""
    else
        echo "No terminal to ask (e.g. inside sbatch)."
    fi
    if [[ $answer != y && $answer != Y && $answer != yes ]]; then
        echo "Not started."
        exit 0
    fi
    confirm="heavy_confirmed=yes"
fi

echo "== Running target $target, mode $mode ($dataset data)"
# shellcheck disable=SC2086  # $confirm is empty or one word
snakemake -s workflows/Snakefile --profile "$profile" "$target" "$@" --config "dataset=$dataset" "mode=$mode" $confirm
