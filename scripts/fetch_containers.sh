#!/usr/bin/env bash
# Fetch every container image and tool this project needs (config/containers.yaml), then test them.
# Run once per machine, from the project folder, in the croc_toga2 environment, on Linux with Apptainer
# (Mac: inside the Lima VM; server: load the apptainer module first if it has one):
#     bash scripts/fetch_containers.sh                      Mac VM: SIF files; builds the TOGA2 image
#     bash scripts/fetch_containers.sh --toga2-sif <toga2.sif>
#                                                           server: SIF files; the TOGA2 image is copied from the SIF
#                                                           built in the Mac VM (same build on both machines)
#     bash scripts/fetch_containers.sh --format sandbox --toga2-sif <toga2.sif>
#                                                           servers that cannot run SIF files: sandbox folders
# Options: --only <name>  fetch/test one image (repeatable); --force  fetch again even if present;
#          --skip-tests   only version checks, not the TOGA2 and make_lastz_chains test data runs.
# What it does:
#   1. pulls the pinned images (linux/amd64) into the images folder (CONTAINER_IMAGES_DIR in refs.env,
#      default tools/images); builds the TOGA2 image from workflows/containers/toga2.def, or copies/unpacks the
#      SIF given with --toga2-sif
#   2. clones the make_lastz_chains pipeline at its tag into tools/
#   3. checks that every tool starts and records its version; runs the test data of TOGA2 and make_lastz_chains
# Not a numbered analysis step: it installs software and produces no data. Writes a log and a report to logs/.

set -euo pipefail

project_dir="$(cd "$(dirname "$0")/.." && pwd)"
cd "$project_dir"

format="sif"
toga2_sif=""
only=""
force="no"
skip_tests="no"
command_line="$0 $*"  # kept for the log: the loop below consumes the arguments
while [ $# -gt 0 ]; do
    case "$1" in
        --format) format="$2"; shift 2 ;;
        --toga2-sif) toga2_sif="$2"; shift 2 ;;
        --only) only="$only $2"; shift 2 ;;
        --force) force="yes"; shift ;;
        --skip-tests) skip_tests="yes"; shift ;;
        *) sed -n '2,17p' "$0"; exit 1 ;;
    esac
done
if [ "$format" != sif ] && [ "$format" != sandbox ]; then
    echo "--format must be sif or sandbox" >&2
    exit 1
fi

stamp="$(date +%Y-%m-%d_%H%M)"
mkdir -p logs
log="$project_dir/logs/fetch_containers_${stamp}.log"
report="$project_dir/logs/fetch_containers_${stamp}_report.md"
versions="$(mktemp)"
status="FAILED"
current_step="start"

# The report is written even if a step fails (RULES.md section 12)
write_report() {
    {
        echo "# fetch_containers.sh — $status"
        echo
        if [ "$status" = "FAILED" ]; then
            echo "**Failed at step: $current_step.** See the full log: \`logs/$(basename "$log")\`"
            echo
        fi
        echo "- Machine: $(uname -s) $(uname -m), $(apptainer --version 2>/dev/null || echo 'apptainer not found')"
        echo "- Images folder: \`${images_dir:-?}\` (format: $format)"
        echo "- Images and sources: \`config/containers.yaml\` (pinned by sha256 digest)"
        echo "- TOGA2 image built from \`workflows/containers/toga2.def\`"
        echo "- Tests of the tools' own test data: $([ "$skip_tests" = yes ] && echo skipped || echo run, see below)"
        echo
        echo "## Tool versions found in the images"
        echo
        echo "| image | check | result |"
        echo "|---|---|---|"
        cat "$versions"
        echo
        echo "Caveats: lines starting with WARNING in the full log."
    } > "$report"
    rm -f "$versions"
    echo "Report: $report"
}
trap write_report EXIT

exec > >(tee -a "$log") 2>&1
echo "fetch_containers.sh started $(date)"
echo "Command: $command_line"

step() { current_step="$1"; echo; echo "=== $1 ($(date +%H:%M:%S))"; }
trap 'echo "ERROR: stopped at line $LINENO: $BASH_COMMAND"' ERR

step "settings"
if ! command -v apptainer > /dev/null; then
    echo "ERROR: apptainer not found (on servers with modules: load the apptainer module first)"
    exit 1
fi
command -v python > /dev/null && python -c "import yaml" 2> /dev/null \
    || { echo "ERROR: run inside the croc_toga2 environment (needs python with pyyaml)"; exit 1; }
refs_file="${REFS_ENV:-$HOME/refs.env}"
images_dir=""
if [ -f "$refs_file" ]; then
    # (optional variable: no match is fine, hence '|| true')
    images_dir="$({ grep -E '^(export )?CONTAINER_IMAGES_DIR=' "$refs_file" || true; } | tail -1 | cut -d= -f2- | tr -d "\"'")"
    images_dir="$(eval echo "$images_dir")"   # expands $HOME etc., as src/paths.py does
fi
images_dir="${CONTAINER_IMAGES_DIR:-${images_dir:-$project_dir/tools/images}}"
mkdir -p "$images_dir" "$project_dir/tools/nextflow_home"
# Apptainer's download cache and build space next to the images (home folders on clusters are small)
export APPTAINER_CACHEDIR="${APPTAINER_CACHEDIR:-$images_dir/.cache}"
export APPTAINER_TMPDIR="${APPTAINER_TMPDIR:-$images_dir/.tmp}"
mkdir -p "$APPTAINER_CACHEDIR" "$APPTAINER_TMPDIR"
# All images are linux/amd64: on an arm64 machine (Mac VM) ask for amd64 explicitly; it runs through Rosetta
arch_option=""
if [ "$(uname -m)" != "x86_64" ]; then
    arch_option="--arch amd64"
fi
echo "images folder: $images_dir"
echo "format: $format; arch option: ${arch_option:-none}"

# name<TAB>source-or-build<TAB>version, one line per image
image_list="$(python - <<'EOF'
import yaml
containers = yaml.safe_load(open("config/containers.yaml"))
for name, image in containers["images"].items():
    print(name, image.get("source") or "build:" + image["build"], image["version"], sep="\t")
pipeline = containers["make_lastz_chains_pipeline"]
print("PIPELINE", pipeline["repository"], pipeline["tag"], sep="\t")
EOF
)"
wanted() { [ -z "$only" ] || [[ " $only " == *" $1 "* ]]; }
image_path() { if [ "$format" = sif ]; then echo "$images_dir/$1.sif"; else echo "$images_dir/$1"; fi; }

# A failing image, check or test is recorded and the script goes on with the rest, so one run shows everything;
# the run counts as FAILED at the end if anything failed.
failures=""
record_failure() { failures="$failures $1"; echo "ERROR: $1 failed"; echo "| $1 | | FAILED (see log) |" >> "$versions"; }

step "fetch images"
while IFS=$'\t' read -r name source version; do
    [ "$name" = PIPELINE ] && continue
    wanted "$name" || continue
    target="$(image_path "$name")"
    if [ -e "$target" ] && [ "$force" = no ]; then
        echo "$name: present ($target)"
        continue
    fi
    rm -rf "$target"
    echo "$name $version: fetching into $target ($(date +%H:%M:%S))"
    fetched="yes"
    if [ "$source" != "${source#build:}" ]; then
        definition="${source#build:}"
        if [ -n "$toga2_sif" ] && [ "$format" = sif ]; then
            # the SIF built elsewhere (Mac VM), so that every machine runs the same TOGA2 build
            cp "$toga2_sif" "$target" || fetched="no"
            echo "$name: copied from $toga2_sif, sha256 $(sha256sum "$target" | cut -d ' ' -f 1)"
        elif [ -n "$toga2_sif" ]; then
            apptainer build --sandbox "$target" "$toga2_sif" || fetched="no"
        elif [ "$format" = sif ]; then
            # --fakeroot: build without root rights (works in the Lima VM)
            apptainer build --fakeroot "$target" "$definition" || fetched="no"
        else
            echo "ERROR: $name must be built from $definition, which needs a SIF-capable machine. Build toga2.sif"
            echo "       on the Mac VM (this script) and copy it here, then rerun with --toga2-sif <file>."
            fetched="no"
        fi
    elif [ "$format" = sif ]; then
        # shellcheck disable=SC2086  # $arch_option is empty or two words
        apptainer pull $arch_option "$target" "$source" || fetched="no"
    else
        # shellcheck disable=SC2086
        apptainer build $arch_option --sandbox "$target" "$source" || fetched="no"
    fi
    if [ "$fetched" = no ]; then
        rm -rf "$target"
        record_failure "image $name"
    fi
done <<< "$image_list"

step "make_lastz_chains pipeline code"
repository="$(echo "$image_list" | awk -F'\t' '$1 == "PIPELINE" {print $2}')"
tag="$(echo "$image_list" | awk -F'\t' '$1 == "PIPELINE" {print $3}')"
pipeline_dir="$project_dir/tools/make_lastz_chains_$tag"
if [ ! -d "$pipeline_dir/.git" ]; then
    git clone --branch "$tag" --depth 1 "$repository" "$pipeline_dir" || record_failure "clone make_lastz_chains"
fi
if [ -d "$pipeline_dir/.git" ]; then
    echo "make_lastz_chains pipeline: $(git -C "$pipeline_dir" describe --tags) in $pipeline_dir"
    echo "| pipeline | make_lastz_chains code | $(git -C "$pipeline_dir" describe --tags) |" >> "$versions"
fi

step "tool checks"
# Run a command in an image and record its first output line
check() {
    local name="$1" label="$2" command="$3" output
    wanted "$name" || return 0
    if [ ! -e "$(image_path "$name")" ]; then
        echo "| $name | $label | not checked: image missing |" >> "$versions"
        return 0
    fi
    if ! output="$(apptainer exec --cleanenv --env PYTHONNOUSERSITE=1 "$(image_path "$name")" bash -c "$command" 2>&1)"; then
        echo "$output" | tail -5
        record_failure "check $name: $label"
        return 0
    fi
    # skip empty lines and Apptainer's own notes (server: "INFO:    fuse2fs not found, ...")
    output="$(echo "$output" | { grep -v -e '^\s*$' -e '^INFO: ' || true; } | head -1)"
    echo "ok: $name: $label: $output"
    echo "| $name | $label | ${output//|/\\|} |" >> "$versions"
}
check make_lastz_chains "lastz" "lastz --version 2>&1 | grep -i version"
check make_lastz_chains "chainc" "chainc --version"
check toga2 "TOGA2 tag" "git -c safe.directory=/opt/TOGA2 -C /opt/TOGA2 describe --tags"
check toga2 "CESAR2 starts" "/opt/TOGA2/CESAR2.0/cesar --help 2>&1 | grep '^Cesar'"
check toga2 "CESAR2 patch" "grep 'PROFILE_FILENAME_LENGTH 1024' /opt/TOGA2/CESAR2.0/src/Profile.h"
# TOGA2 reads SpliceAI tracks with bigWigToWig -bed= (conda's 482 lacks it: TOGA2 then silently skips SpliceAI)
check toga2 "bigWigToWig -bed option" "bigWigToWig 2>&1 | grep -m1 -- '-bed='"
check toga2 "Nextflow" "nextflow -version 2>&1 | grep -m1 -i version"
check toga2 "PRANK commit" "git -c safe.directory='*' -C /opt/TOGA2/bin/prank log -1 --format='%h %cs'"
check toga2 "IQ-TREE 2" "iqtree2 --version 2>&1 | grep -m1 'IQ-TREE'"
check busco "BUSCO" "busco --version"
check omark "OMArk" "python -c 'import importlib.metadata as m; print(\"omark\", m.version(\"omark\"))'"
check omark "OMAmer" "python -c 'import importlib.metadata as m; print(\"omamer\", m.version(\"omamer\"))'"
check fcs_gx "FCS-GX run_gx.py" "command -v run_gx.py"
# run_gx.py sends usage data to NCBI only with --phone-home-label (rule 02 never passes it); fail if that changed
check fcs_gx "FCS-GX usage reporting" 'f=$(command -v run_gx.py)
if grep -q "if not args.phone_home_label:" "$f"; then
    echo "off: run_gx.py reports only with --phone-home-label (not used)"
else
    echo "run_gx.py reporting code changed: review before running step 02"; exit 1
fi'
check repeats "RepeatMasker" "RepeatMasker -v"
check repeats "RepeatModeler" "RepeatModeler --version"

if [ "$skip_tests" = no ] && wanted toga2 && [ -e "$(image_path toga2)" ]; then
    step "TOGA2 test data"
    test_dir="$project_dir/tools/tests/toga2_$stamp"
    mkdir -p "$test_dir"
    bed="$test_dir/output/query_annotation.bed"
    if (cd "$test_dir" && apptainer exec --cleanenv --env PYTHONNOUSERSITE=1 \
            --env NXF_HOME="$project_dir/tools/nextflow_home" --bind "$project_dir" "$(image_path toga2)" \
            python /opt/TOGA2/toga2.py test -o "$test_dir/output") && [ -s "$bed" ]; then
        echo "| toga2 | test data run | OK: $(wc -l < "$bed") projections in query_annotation.bed |" >> "$versions"
    else
        record_failure "TOGA2 test data run"
    fi
fi

if [ "$skip_tests" = no ] && wanted make_lastz_chains && [ -e "$(image_path make_lastz_chains)" ] \
        && [ -d "$pipeline_dir/.git" ]; then
    step "make_lastz_chains test data"
    test_dir="$project_dir/tools/tests/make_lastz_chains_$stamp"
    mkdir -p "$test_dir"
    # the pipeline's own test settings (test profile), but with the container and the local executor
    cat > "$test_dir/params.json" <<EOF
{"reference_name": "test_ref", "query_name": "test_query",
 "reference_genome": "$pipeline_dir/test_data/test_reference.fa",
 "query_genome": "$pipeline_dir/test_data/test_query.fa",
 "outdir": "$test_dir/results", "use_container": true,
 "seq1_chunk": 10000000, "seq2_chunk": 10000000, "seq1_lap": 0, "seq2_lap": 10000,
 "lastz_y": 9400, "lastz_h": 2000, "lastz_l": 3000, "lastz_k": 2400, "lastz_q": null,
 "min_chain_score": 1000, "chain_linear_gap": "loose", "bundle_psl_max_bases": 1000000,
 "skip_fill_chains": false, "skip_fill_unmask": false, "num_fill_jobs": 1000, "fill_insert_chain_min_score": 5000,
 "fill_gap_max_size_t": 20000, "fill_gap_max_size_q": 20000, "fill_gap_min_size_t": 30, "fill_gap_min_size_q": 30,
 "fill_lastz_k": 2000, "fill_lastz_l": 3000, "skip_clean_chain": false}
EOF
    cat > "$test_dir/nextflow.config" <<EOF
apptainer.runOptions = '--bind $project_dir'
process.resourceLimits = [cpus: 2, memory: 4.GB, time: 1.h]
executor.cpus = 4
executor.memory = '8 GB'
EOF
    export NXF_HOME="$project_dir/tools/nextflow_home" NXF_CONTAINER_IMAGE="$(image_path make_lastz_chains)"
    final="$test_dir/results/07_final/test_ref.test_query.allfilled.chain.gz"
    if (cd "$test_dir" && nextflow run "$pipeline_dir/main.nf" -params-file params.json -c nextflow.config \
            -profile apptainer,local -w work) && [ -s "$final" ]; then
        echo "| make_lastz_chains | test data run | OK: $(gzip -dc "$final" | grep -c '^chain') chains |" >> "$versions"
    else
        record_failure "make_lastz_chains test data run"
    fi
fi

current_step="done"
if [ -n "$failures" ]; then
    echo "fetch_containers.sh finished $(date) with failures:$failures"
    current_step="finished, but failed:$failures"
    exit 1
fi
status="OK"
echo "fetch_containers.sh finished $(date)"
