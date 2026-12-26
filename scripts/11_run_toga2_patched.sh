#!/usr/bin/env bash
# Step 11: repeat the mock TOGA2 run of step 06 with the patched UTR step (scripts/11_build_utr_projector.sh).
# The patched program replaces the original only inside this run (bind mount); the image is not changed.
# Same command as rule toga2_run on the mock data; output in data/interim/mock/11_utr_fix/toga2_<reference>.
# Run on Linux with Apptainer (Mac: in the Lima VM); ~3 min per reference.
#
# usage: bash scripts/11_run_toga2_patched.sh csia_Csi_T2T_1.0|amis_rAllMis1
set -euo pipefail
reference=${1:?usage: 11_run_toga2_patched.sh csia_Csi_T2T_1.0|amis_rAllMis1}
project=$(cd "$(dirname "$0")/.." && pwd)
cd "$project"
mock=$project/data/interim/mock
input=$mock/04_${reference}_toga2_input
patched=$mock/11_utr_fix/utr_projector_patched
out=data/interim/mock/11_utr_fix/toga2_$reference
log=logs/mock/11_toga2_patched_${reference}_$(date +%Y-%m-%d_%H%M).log

test -x "$patched" || { echo "missing $patched: run scripts/11_build_utr_projector.sh"; exit 1; }
test ! -e "$out" || { echo "$out exists: remove it first to run again"; exit 1; }
apptainer exec --cleanenv --env PYTHONNOUSERSITE=1 --env NXF_HOME="$project/tools/nextflow_home" --bind "$project" \
    --bind "$patched:/opt/TOGA2/src/rust/target/release/utr_projector" tools/images/toga2.sif \
    python /opt/TOGA2/toga2.py run \
    --ref_2bit "$mock/04_$reference.2bit" --query_2bit "$mock/04_crhom_ASM3850303v1.2bit" \
    --chain_file "$mock/05_${reference}_vs_crhom_ASM3850303v1.chain.gz" \
    --ref_annotation "$input/toga.transcripts.bed" -i "$input/toga.isoforms.tsv" -u12 "$input/toga.U12introns.bed" \
    --cesar_profile_dir "$input/CESAR2.0_profiles" \
    --cesar_non_canon_u12_acceptor "$input/CESAR2.0_profiles/equiprobable_acceptor.tsv" \
    -sai "$mock/06_crhom_ASM3850303v1_spliceai" -mcs 15000 -minscore 15000 \
    -b 3,5,7,10,15 -jb 500,20,20,10,5 -ml 15 -max_t 24 -c local -nc "$mock/06_toga2_nextflow_config" \
    -o "$out" -name "${reference%%_*}_mock" --local_tmp -v > "$log" 2>&1 || { echo "FAILED, see $log"; exit 1; }
echo "done: $out (log: $log)"
