#!/usr/bin/env bash
# Start the Snakemake workflow. For the full data it first lists the heavy jobs that would run (FCS-GX,
# RepeatModeler/RepeatMasker, SpliceAI, LASTZ chains, TOGA2 runs), with rough resource needs, and asks y/N.
# Only after "y" are they allowed (the workflow refuses them otherwise; owner, 2026-12-08).
#
# Usage (project folder, croc_toga2 environment active):
#   bash scripts/run_workflow.sh <target> <mock|full> [more snakemake options]
#   e.g. bash scripts/run_workflow.sh step05 full
#        bash scripts/run_workflow.sh step08 mock --rerun-triggers mtime
# Targets: step01 ... step08 (see workflows/Snakefile), or any output file.
# Runs on Linux with Apptainer: on the Mac inside the Lima VM ('limactl shell apptainer'), on the server after
# 'module load PDC/<version> apptainer'. Tools run in containers (fetch them once: scripts/fetch_containers.sh).
# Profile: workflows/profiles/slurm where SLURM is installed (sbatch found), otherwise workflows/profiles/local;
# PROFILE=<folder> overrides. Full data without SLURM (the Mac VM) is refused: full runs happen on the server only.
# On the server, run it inside tmux or screen: Snakemake must keep running while its SLURM jobs run (days).
# The answer is read from the terminal: without one (e.g. inside sbatch) the heavy jobs are not started.

set -euo pipefail

if [[ $# -lt 2 ]]; then
    sed -n '2,17p' "$0"
    exit 1
fi
target=$1
dataset=$2
shift 2
if [[ $dataset != mock && $dataset != full ]]; then
    echo "dataset must be mock or full, not '$dataset'" >&2
    exit 1
fi
if [[ $(uname) == Darwin ]]; then
    echo "Run this inside the Linux VM: limactl shell apptainer (see docs/server_run_guide.md)." >&2
    exit 1
fi
if ! command -v apptainer > /dev/null; then
    echo "apptainer not found (server: module load PDC/<version> apptainer)." >&2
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

# heavy rules: the list in the Snakefile (one source)
heavy_rules=$(grep '^HEAVY_RULES' workflows/Snakefile | grep -o '"[a-z0-9_]*"' | tr -d '"' | tr '\n' ' ')

# rough needs per heavy job on the full data (docs/resources.md)
describe() {
    case $1 in
        fcs_gx) echo "FCS-GX: 48 CPUs, 512 GiB RAM node (partition server.partition_memory), ~10 min-1 h" ;;
        repeatmodeler) echo "RepeatModeler: 32 CPUs, 64-128 GB, 2-5 days" ;;
        repeatmasker) echo "RepeatMasker: 32 CPUs, 16-32 GB, 0.5-1 day" ;;
        toga2_spliceai) echo "SpliceAI (TOGA2): one whole-node SLURM job (500 chunks x 24 GB inside), up to 24 h" ;;
        make_lastz_chains) echo "LASTZ chains: ~1,000-3,000 small SLURM jobs, 0.5-3 days per reference" ;;
        toga2_run) echo "TOGA2 run: one whole-node SLURM job per reference, up to 24 h" ;;
        *) echo "$1" ;;
    esac
}

echo "== Dry run: $target, $dataset data, profile $profile"
plan=$(snakemake -s workflows/Snakefile --profile "$profile" "$target" "$@" -n --quiet rules --config "dataset=$dataset")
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

echo "== Running $target ($dataset)"
# shellcheck disable=SC2086  # $confirm is empty or one word
snakemake -s workflows/Snakefile --profile "$profile" "$target" "$@" --config "dataset=$dataset" $confirm
