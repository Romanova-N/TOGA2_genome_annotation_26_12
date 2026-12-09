#!/usr/bin/env bash
# Install everything this project needs that is not built by Snakemake itself. Run once per machine
# (Mac and server), from the project folder:
#     bash scripts/install_tools.sh
#
# What it does:
#   1. creates the conda environments croc_toga2 (main), croc_toga2_tool (TOGA2), croc_lastz_chains
#   2. clones make_lastz_chains v2.0.9 and TOGA2 v2.0.12 into the folders set in ~/refs.env
#   3. builds TOGA2, using the UCSC tools from conda instead of the Linux-only downloads in its Makefile
#   4. runs the test data of both tools
# Needs in ~/refs.env:  TOGA2_DIR, MAKE_LASTZ_CHAINS_DIR  (see config/refs.example.env)
# Not a numbered analysis step: it installs software and produces no data.

set -euo pipefail

TOGA2_VERSION="v2.0.12"
MAKE_LASTZ_CHAINS_VERSION="v2.0.9"
UCSC_TOOLS_FOR_TOGA2="twoBitToFa faToTwoBit wigToBigWig bigBedToBed bedToBigBed ixIxx"

project_dir="$(cd "$(dirname "$0")/.." && pwd)"
stamp="$(date +%Y-%m-%d_%H%M)"
log="$project_dir/logs/install_tools_${stamp}.log"
report="$project_dir/logs/install_tools_${stamp}_report.md"
status="FAILED"          # changed to OK at the very end
current_step="start"

# The report is written even if a step fails (RULES.md section 12)
write_report() {
    {
        echo "# install_tools.sh — $status"
        echo
        [ "$status" = "FAILED" ] && echo "**Failed at step: $current_step.** See the full log: \`logs/$(basename "$log")\`" && echo
        echo "- Machine: $(uname -s) $(uname -m)"
        echo "- TOGA2: $TOGA2_VERSION in \`\$TOGA2_DIR\`; make_lastz_chains: $MAKE_LASTZ_CHAINS_VERSION in \`\$MAKE_LASTZ_CHAINS_DIR\`"
        echo "- Environments: croc_toga2, croc_toga2_tool, croc_lastz_chains"
        echo "- UCSC tools for TOGA2 are linked from conda (Makefile downloads Linux-only binaries)"
        echo "- Caveats: see warnings (lines starting with WARNING) in the full log"
    } > "$report"
    echo "Report: $report"
}
trap write_report EXIT

mkdir -p "$project_dir/logs"
exec > >(tee -a "$log") 2>&1
echo "install_tools.sh started $(date)"
echo "Command: $0 $*"

step() { current_step="$1"; echo; echo "=== $1 ($(date +%H:%M:%S))"; }

step "read ~/refs.env"
# shellcheck disable=SC1090
source "$HOME/refs.env"
: "${TOGA2_DIR:?TOGA2_DIR is not set in ~/refs.env}"
: "${MAKE_LASTZ_CHAINS_DIR:?MAKE_LASTZ_CHAINS_DIR is not set in ~/refs.env}"
echo "TOGA2_DIR=$TOGA2_DIR"
echo "MAKE_LASTZ_CHAINS_DIR=$MAKE_LASTZ_CHAINS_DIR"

# Optional third argument: platform (e.g. osx-64)
# (no bash arrays here: macOS /bin/bash 3.2 treats an empty array as unset under 'set -u')
create_env() {
    local env_name="$1" env_file="$2" platform="${3:-}"
    local action="create"
    if mamba env list | awk '{print $1}' | grep -qx "$env_name"; then
        echo "Environment $env_name exists; updating it from $env_file"
        action="update"
    fi
    if [ -n "$platform" ]; then
        # CONDA_SUBDIR instead of --platform: 'mamba env update' has no --platform option
        CONDA_SUBDIR="$platform" mamba env "$action" -n "$env_name" -f "$env_file"
    else
        mamba env "$action" -n "$env_name" -f "$env_file"
    fi
}

env_prefix() {
    mamba env list | awk -v name="$1" '$1 == name {print $NF}'
}

# On Apple Silicon the chain tools come as Intel builds (see workflows/envs/lastz_chains.yml)
lastz_chains_platform=""
if [ "$(uname -s)" = "Darwin" ] && [ "$(uname -m)" = "arm64" ]; then
    lastz_chains_platform="osx-64"
    existing_prefix="$(env_prefix croc_lastz_chains)"
    if [ -n "$existing_prefix" ] && file -L "$existing_prefix/bin/python3" | grep -q arm64; then
        echo "croc_lastz_chains exists as an arm64 environment; removing it to recreate it as osx-64"
        mamba env remove -n croc_lastz_chains -y
    fi
fi

step "conda environments"
create_env croc_toga2 "$project_dir/environment.yml"
create_env croc_toga2_tool "$project_dir/workflows/envs/toga2.yml"
create_env croc_lastz_chains "$project_dir/workflows/envs/lastz_chains.yml" "$lastz_chains_platform"

step "UCSC tools start"
# A UCSC tool run without arguments prints its usage. A broken build stops with a 'Library not loaded' error.
check_tools_start() {
    local env_name="$1"; shift
    local tool output
    for tool in "$@"; do
        output="$(mamba run -n "$env_name" "$tool" 2>&1 || true)"
        if echo "$output" | grep -q -E "Library not loaded|dyld|command not found"; then
            echo "ERROR: $tool in $env_name does not start:"
            echo "$output" | head -5
            exit 1
        fi
        echo "ok: $env_name/$tool"
    done
}
check_tools_start croc_toga2 faToTwoBit twoBitInfo twoBitToFa
check_tools_start croc_toga2_tool $UCSC_TOOLS_FOR_TOGA2
check_tools_start croc_lastz_chains twoBitToFa faToTwoBit pslSortAcc axtChain chainAntiRepeat chainMergeSort \
    chainCleaner chainSort chainScore chainNet axtToPsl chainFilter lastz

step "clone make_lastz_chains $MAKE_LASTZ_CHAINS_VERSION"
if [ ! -d "$MAKE_LASTZ_CHAINS_DIR/.git" ]; then
    git clone --branch "$MAKE_LASTZ_CHAINS_VERSION" --depth 1 \
        https://github.com/hillerlab/make_lastz_chains.git "$MAKE_LASTZ_CHAINS_DIR"
fi
git -C "$MAKE_LASTZ_CHAINS_DIR" describe --tags

# Patch (2026-12-08): v2.0.9 copies each genome piece from .2bit to FASTA with py2bit before LASTZ, but opens the
# .2bit without soft-masking, so LASTZ seeds in repeats too (v2.0.8 gave LASTZ the .2bit itself, which keeps the
# masking). Opening with storeMasked=True restores the masking. Two lines in standalone_scripts/run_lastz.py;
# safe to run again. The test run below checks that the tool still works.
step "patch make_lastz_chains: keep soft-masking for LASTZ"
run_lastz="$MAKE_LASTZ_CHAINS_DIR/standalone_scripts/run_lastz.py"
perl -pi -e 's/py2bit\.open\(path\)/py2bit.open(path, True)/; s/py2bit\.open\(two_bit_path\)/py2bit.open(two_bit_path, True)/' "$run_lastz"
if [ "$(grep -c 'py2bit.open(.*, True)' "$run_lastz")" -ne 2 ] || grep -q 'py2bit.open([a-z_]*)' "$run_lastz"; then
    echo "ERROR: make_lastz_chains soft-masking patch did not apply as expected (has run_lastz.py changed?)"
    exit 1
fi
echo "make_lastz_chains patched: py2bit opens .2bit files with soft-masking"
git -C "$MAKE_LASTZ_CHAINS_DIR" diff --stat

step "clone TOGA2 $TOGA2_VERSION"
if [ ! -d "$TOGA2_DIR/.git" ]; then
    git clone --branch "$TOGA2_VERSION" --recurse-submodules \
        https://github.com/hillerlab/TOGA2.git "$TOGA2_DIR"
fi
git -C "$TOGA2_DIR" describe --tags

step "TOGA2 Python packages"
# TOGA2's requirements list 'importlib', an old PyPI backport of a module that is built into Python 3.
# Its installer fails on Python 3 (its own importlib/ folder hides the real one), so that line is skipped.
requirements_file="$(mktemp)"
grep -v -x "importlib" "$TOGA2_DIR/assets/requirements/requirements.txt" > "$requirements_file"
echo "WARNING: skipped 'importlib' from TOGA2 requirements (Python 3 built-in; PyPI backport does not install)"
mamba run -n croc_toga2_tool python -m pip install -r "$requirements_file"
rm "$requirements_file"

step "TOGA2 UCSC tools from conda"
mkdir -p "$TOGA2_DIR/bin"
for tool in $UCSC_TOOLS_FOR_TOGA2; do
    tool_path="$(mamba run -n croc_toga2_tool which "$tool")"
    ln -sf "$tool_path" "$TOGA2_DIR/bin/$tool"
    echo "linked $tool -> $tool_path"
done

step "TOGA2 build"
# Same targets as 'make' (build) except install_binaries, which downloads Linux-only UCSC binaries,
# and install_python, which is the pip step above
mamba run -n croc_toga2_tool make -C "$TOGA2_DIR" chmod build_c

# CESAR2 patch: it builds "<cesar dir>/extra/tables/<clade>/<profile path>" in a 256-byte buffer even when the
# profile path is absolute. Long project paths overflow it: macOS stops CESAR (SIGTRAP, exit 133), Linux may
# silently corrupt memory. Raise the limit to 1024 (CESAR's own PATH_STRING_LENGTH) and bound the four writes.
cesar_src="$TOGA2_DIR/CESAR2.0/src"
perl -pi -e 's/#define PROFILE_FILENAME_LENGTH 256/#define PROFILE_FILENAME_LENGTH 1024/' "$cesar_src/Profile.h"
perl -pi -e 's/sprintf\((fileInsideBinaryLocation|pathInsideBinaryLocation), /snprintf($1, PROFILE_FILENAME_LENGTH, /' \
    "$cesar_src/Cesar.c"
if ! grep -q "#define PROFILE_FILENAME_LENGTH 1024" "$cesar_src/Profile.h" \
    || [ "$(grep -c 'snprintf([a-zA-Z]*BinaryLocation, PROFILE_FILENAME_LENGTH' "$cesar_src/Cesar.c")" -ne 4 ]; then
    echo "ERROR: CESAR2 profile-path patch did not apply; check $cesar_src/Profile.h and Cesar.c"
    exit 1
fi
rm -f "${cesar_src:?}"/*.o   # the Makefile does not track headers: rebuild every object with the new limit
git -C "$TOGA2_DIR/CESAR2.0" diff --stat || true

# CESAR2: its Makefile ends with 'mv CESAR cesar'. On macOS (case-insensitive disk) both names are the same file,
# so that last command fails although the program was built. Check the program itself instead of make's exit code.
mamba run -n croc_toga2_tool make -C "$TOGA2_DIR/CESAR2.0" \
    || echo "WARNING: CESAR2 make returned an error; checking whether the cesar program was built anyway"
# (cesar --help prints its help text but exits with code 1, so look for the text instead)
cesar_help="$("$TOGA2_DIR/CESAR2.0/cesar" --help 2>&1 || true)"
if ! echo "$cesar_help" | grep -q "^Cesar"; then
    echo "ERROR: CESAR2 program $TOGA2_DIR/CESAR2.0/cesar is missing or does not run"
    exit 1
fi
echo "CESAR2 program OK: $TOGA2_DIR/CESAR2.0/cesar"

mamba run -n croc_toga2_tool make -C "$TOGA2_DIR" build_cython build_rust
mamba run -n croc_toga2_tool make -C "$TOGA2_DIR" install_postoga
# Optional third-party tools (PRANK, IqTree2: only for TOGA2's sequence-alignment mode, not used here)
mamba run -n croc_toga2_tool make -C "$TOGA2_DIR" install_third_party \
    || echo "WARNING: install_third_party failed (optional tools; intronIC comes with the pip requirements)"
mamba run -n croc_toga2_tool make -C "$TOGA2_DIR" train_models

step "TOGA2 test run"
(cd "$TOGA2_DIR" && mamba run -n croc_toga2_tool ./toga2.py test)

step "make_lastz_chains test run"
# Two quirks of v2.0.9, handled the same way in the real workflow (step 05):
# 1. Its Nextflow scripts use the old syntax that Nextflow >= 25.10 rejects by default -> legacy parser.
# 2. FASTA input (or names containing '.') makes it write a 2bit v1 file ('faToTwoBit -long') that its own
#    twobitreader step cannot read. So it gets 2bit v0 files made with plain faToTwoBit, names without dots.
export NXF_SYNTAX_PARSER=v1
test_out="$(mktemp -d)"
mamba run -n croc_lastz_chains faToTwoBit "$MAKE_LASTZ_CHAINS_DIR/test_data/test_reference.fa" "$test_out/target.2bit"
mamba run -n croc_lastz_chains faToTwoBit "$MAKE_LASTZ_CHAINS_DIR/test_data/test_query.fa" "$test_out/query.2bit"
(cd "$MAKE_LASTZ_CHAINS_DIR" && mamba run -n croc_lastz_chains python make_chains.py target query \
    "$test_out/target.2bit" "$test_out/query.2bit" --pd "$test_out/test_out" -f --chaining_memory 16)
if [ ! -s "$test_out/test_out/target.query.final.chain.gz" ]; then
    echo "ERROR: make_lastz_chains test produced no final chain file"
    exit 1
fi
echo "make_lastz_chains test OK: final chain file produced"
rm -rf "$test_out"

step "versions"
mamba run -n croc_toga2 snakemake --version
mamba run -n croc_lastz_chains lastz --version || true
mamba run -n croc_toga2_tool python --version

status="OK"
current_step="done"
echo "install_tools.sh finished $(date)"
