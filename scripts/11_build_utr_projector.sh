#!/usr/bin/env bash
# Step 11: compile TOGA2's UTR step (utr_projector) with workflows/containers/toga2_utr_fragments.patch applied.
# Takes the source from the TOGA2 image and uses its Rust compiler; the image itself is not changed.
# Run on Linux with Apptainer (Mac: in the Lima VM). First build ~2 min (downloads Rust libraries), later seconds.
#
# usage: bash scripts/11_build_utr_projector.sh
set -euo pipefail
project=$(cd "$(dirname "$0")/.." && pwd)
image=$project/tools/images/toga2.sif
build=${UTR_BUILD_DIR:-$HOME/utr_projector_build}   # compiler files, outside the project
out=$project/data/interim/mock/11_utr_fix

mkdir -p "$build" "$out"
rm -rf "$build/src"
apptainer exec --cleanenv --env CARGO_HOME="$build/cargo" --bind "$project" --bind "$build" "$image" bash -c "
    set -euo pipefail
    mkdir -p $build/src/src/rust
    cp -r /opt/TOGA2/src/rust/Cargo.toml /opt/TOGA2/src/rust/Cargo.lock /opt/TOGA2/src/rust/src $build/src/src/rust/
    chmod -R u+w $build/src
    cd $build/src
    patch -p1 < $project/workflows/containers/toga2_utr_fragments.patch
    cargo build --release --locked --bin utr_projector --manifest-path src/rust/Cargo.toml --target-dir $build/target
"
cp "$build/target/release/utr_projector" "$out/utr_projector_patched"
echo "built: $out/utr_projector_patched"
