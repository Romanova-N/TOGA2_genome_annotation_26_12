#!/usr/bin/env bash
# Download the input data this project needs, on each machine (Mac and server), from the project folder:
#     bash scripts/download_data.sh
# It restarts itself in the background and returns at once, so the download keeps running when the terminal is
# closed or the SSH connection drops; on the Mac it also keeps the computer awake (caffeinate; only on power, and
# not with the lid closed). Inside a SLURM job, or with --foreground, it runs in the terminal instead.
# To stop it:  kill $(cat logs/.download_data.pid)
# If it is interrupted anyway, run it again: finished files are skipped and partial files are resumed.
#
# What it downloads:
#   1. NCBI files of every genome in metadata/genomes.tsv. References: genome + GFF + proteins; comparison
#      genomes: GFF + proteins. Query: its assembly, only if the file CRHOM_GENOME_FA (~/refs.env) does not exist
#      yet; it is then also unpacked to that path (the query lives outside the project, used by many projects).
#      -> data/raw/<genome_id>/, file names as on the NCBI FTP site, checked against NCBI's md5checksums.txt
#   2. BUSCO lineage from config/params.yaml (sauropsida_odb10) -> $BUSCO_DOWNLOADS_DIR/lineages/
#   3. OMAmer database for OMArk -> $OMAMER_DB (file name decides which database, e.g. LUCA.h5)
# Every file is checked against the md5 published by its source and then made read-only.
# Needs in ~/refs.env: CRHOM_GENOME_FA, BUSCO_DOWNLOADS_DIR, OMAMER_DB (see config/refs.example.env).
# Not a numbered analysis step: it fetches inputs and produces no results.

set -euo pipefail

# OMAmer databases, OMA release May 2026 (published 2026-06-23). Pinned so both machines get the same database.
OMAMER_ZENODO_RECORD="20814376"
NCBI_FTP="https://ftp.ncbi.nlm.nih.gov/genomes/all"
BUSCO_DATA="https://busco-data.ezlab.org/v5/data"

project_dir="$(cd "$(dirname "$0")/.." && pwd)"
script_path="$project_dir/scripts/$(basename "$0")"
lock="$project_dir/logs/.download_data.pid"

# Only one download at a time: a second one would write to the same partial files
if [ -f "$lock" ] && kill -0 "$(cat "$lock")" 2>/dev/null; then
    echo "ERROR: another download_data.sh is running (process $(cat "$lock")). Stop it first or wait."
    exit 1
fi

# ---------------------------------------------------------------------------------------------------------------
# Start in the background (unless already there, inside SLURM, or asked not to)
# ---------------------------------------------------------------------------------------------------------------
if [ "${DOWNLOAD_DATA_CHILD:-0}" != "1" ] && [ -z "${SLURM_JOB_ID:-}" ] && [ "${1:-}" != "--foreground" ]; then
    export DOWNLOAD_DATA_CHILD=1
    export DOWNLOAD_DATA_STAMP="$(date +%Y-%m-%d_%H%M)"
    mkdir -p "$project_dir/logs"
    keep_awake=""
    if [ "$(uname -s)" = "Darwin" ]; then
        keep_awake="caffeinate -i -s"     # -i: no idle sleep; -s: no system sleep while on power
    fi
    # The job ignores the hang-up signal sent when the terminal or SSH session closes (like nohup, which on macOS
    # can refuse to start: "can't detach from console")
    (trap '' HUP; exec $keep_awake bash "$script_path" < /dev/null > /dev/null 2>&1) &
    echo "Download started in the background."
    echo "Stop it:    kill \$(cat logs/.download_data.pid)"
    echo "Follow it:  tail -f logs/download_data_${DOWNLOAD_DATA_STAMP}.log"
    echo "Summary at the end:  logs/download_data_${DOWNLOAD_DATA_STAMP}_report.md"
    exit 0
fi

stamp="${DOWNLOAD_DATA_STAMP:-$(date +%Y-%m-%d_%H%M)}"
log="$project_dir/logs/download_data_${stamp}.log"
report="$project_dir/logs/download_data_${stamp}_report.md"
# All files downloaded so far (all runs), with their md5: the source for data/README.md
files_table="$project_dir/logs/download_data_files.tsv"
status="FAILED"          # changed to OK at the very end
current_step="start"

mkdir -p "$project_dir/logs"
if [ "${DOWNLOAD_DATA_CHILD:-0}" = "1" ]; then
    exec >> "$log" 2>&1
else
    exec > >(tee -a "$log") 2>&1
fi
echo $$ > "$lock"

# The report is written even if a step fails (RULES.md section 12)
write_report() {
    {
        echo "# download_data.sh — $status"
        echo
        if [ "$status" = "FAILED" ]; then
            echo "**Failed at step: $current_step.** See the full log: \`logs/$(basename "$log")\`."
            echo "Run the script again to resume: finished files are skipped, partial (.part) files are continued."
            echo
        fi
        echo "- Machine: $(uname -s) $(uname -m); finished $(date)"
        echo "- NCBI genomes -> \`data/raw/<genome_id>/\` (genomes from \`metadata/genomes.tsv\`)"
        echo "- BUSCO lineage -> \`\$BUSCO_DOWNLOADS_DIR/lineages/\`; OMAmer database -> \`\$OMAMER_DB\`"
        echo "- Every file was checked against the md5 published by its source and made read-only"
        echo "- Caveats: see lines starting with WARNING in the full log"
        echo
        echo "## Files downloaded (all runs so far)"
        echo
        if [ -s "$files_table" ]; then
            echo "| Dataset | File | Size | md5 | Status |"
            echo "|---|---|---|---|---|"
            awk -F'\t' '{print "| " $1 " | " $2 " | " $3 " | " $4 " | " $5 " |"}' "$files_table"
        else
            echo "No files."
        fi
    } > "$report"
    rm -f "$lock"
}
trap write_report EXIT
curl_pid=""
stop() {
    echo "Stopped by a signal"
    if [ -n "$curl_pid" ]; then
        kill "$curl_pid" 2> /dev/null || true
    fi
    exit 143
}
trap stop TERM INT

echo "download_data.sh started $(date)"
echo "Command: $0 $*"

step() { current_step="$1"; echo; echo "=== $1 ($(date +%H:%M:%S))"; }

md5_of() {
    if command -v md5sum > /dev/null; then
        md5sum "$1" | awk '{print $1}'
    else
        md5 -q "$1"
    fi
}

size_of() {
    du -h "$1" | awk '{print $1}'
}

# curl with retries. A dropped connection (sleep, network change) is retried for about an hour.
fetch() {
    local url="$1" output="$2" attempt
    for attempt in $(seq 1 30); do
        # curl runs in the background and the script waits for it: a stop signal then ends the download at once
        # (bash handles signals only after a foreground command has finished)
        curl --fail --location --silent --show-error --continue-at - --output "$output" "$url" &
        curl_pid=$!
        if wait "$curl_pid"; then
            curl_pid=""
            return 0
        fi
        curl_pid=""
        echo "WARNING: download attempt $attempt failed for $url; retrying in 2 minutes"
        sleep 120
    done
    echo "ERROR: could not download $url"
    return 1
}

# Small text files (folder listings, checksum lists): no resume, a fresh copy each attempt
fetch_text() {
    local url="$1" attempt
    for attempt in $(seq 1 30); do
        if curl --fail --location --silent --show-error "$url"; then
            return 0
        fi
        echo "WARNING: download attempt $attempt failed for $url; retrying in 2 minutes" >&2
        sleep 120
    done
    echo "ERROR: could not download $url" >&2
    return 1
}

# Download url to target via target.part, check the md5, then make it read-only.
# A target that already exists was checked when it was made and is skipped.
download_checked() {
    local dataset="$1" url="$2" target="$3" expected_md5="$4"
    local part="$target.part" actual_md5
    if [ -f "$target" ]; then
        echo "exists, skipped: $target"
        return 0
    fi
    # A complete .part file from an interrupted run (killed between download and check) needs no new download
    if [ -s "$part" ] && [ "$(md5_of "$part")" = "$expected_md5" ]; then
        echo "partial file is already complete: $part"
    else
        echo "downloading $url"
        fetch "$url" "$part"
    fi
    actual_md5="$(md5_of "$part")"
    if [ "$actual_md5" != "$expected_md5" ]; then
        rm -f "$part"
        echo "ERROR: md5 mismatch for $target (expected $expected_md5, got $actual_md5); partial file removed, run again"
        exit 1
    fi
    mv "$part" "$target"
    chmod a-w "$target"
    printf '%s\t%s\t%s\t%s\t%s\n' "$dataset" "$target" "$(size_of "$target")" "$actual_md5" \
        "downloaded $(date +%Y-%m-%d)" >> "$files_table"
    echo "ok: $target ($(size_of "$target"), md5 $actual_md5)"
}

# NCBI FTP folder of an assembly, e.g. GCF_062067050.1 -> .../GCF/062/067/050/GCF_062067050.1_Csi_T2T_1.0
ncbi_folder_url() {
    local accession="$1" digits parent folder
    digits="${accession:4:9}"
    parent="$NCBI_FTP/${accession:0:3}/${digits:0:3}/${digits:3:3}/${digits:6:3}"
    folder="$(fetch_text "$parent/" | grep -o "href=\"${accession}_[^\"/]*/\"" | sed 's/^href="//; s/\/"$//' | head -1)"
    if [ -z "$folder" ]; then
        echo "ERROR: no NCBI folder for $accession in $parent" >&2
        return 1
    fi
    echo "$parent/$folder"
}

# ---------------------------------------------------------------------------------------------------------------
step "read ~/refs.env"
# shellcheck disable=SC1090
source "${REFS_ENV:-$HOME/refs.env}"
: "${BUSCO_DOWNLOADS_DIR:?BUSCO_DOWNLOADS_DIR is not set in ~/refs.env}"
: "${OMAMER_DB:?OMAMER_DB is not set in ~/refs.env}"
: "${CRHOM_GENOME_FA:?CRHOM_GENOME_FA is not set in ~/refs.env}"
echo "CRHOM_GENOME_FA=$CRHOM_GENOME_FA"
echo "BUSCO_DOWNLOADS_DIR=$BUSCO_DOWNLOADS_DIR"
echo "OMAMER_DB=$OMAMER_DB"
mkdir -p "$project_dir/data/raw" "$BUSCO_DOWNLOADS_DIR/lineages" "$(dirname "$OMAMER_DB")"
echo "Free space:"
df -h "$project_dir/data/raw" "$BUSCO_DOWNLOADS_DIR" "$(dirname "$OMAMER_DB")"

# ---------------------------------------------------------------------------------------------------------------
step "NCBI genomes"
# Columns of metadata/genomes.tsv: 1 genome_id, 3 role, 4 assembly_accession
while IFS="$(printf '\t')" read -r genome_id role accession; do
    case "$role" in
        *reference*) wanted="_genomic.fna.gz _genomic.gff.gz _protein.faa.gz annotation_hashes.txt" ;;
        *comparison*) wanted="_genomic.gff.gz _protein.faa.gz annotation_hashes.txt" ;;
        query)
            if [ -f "$CRHOM_GENOME_FA" ]; then
                echo "query assembly exists, skipped: $CRHOM_GENOME_FA"
                continue
            fi
            wanted="_genomic.fna.gz"
            ;;
        *) echo "skipped $genome_id (role: $role)"; continue ;;
    esac
    # Small description files: assembly sequence report, contiguity statistics (+ annotation release, see above)
    wanted="$wanted _assembly_report.txt _assembly_stats.txt"

    echo
    echo "--- $genome_id ($accession, role: $role)"
    folder_url="$(ncbi_folder_url "$accession")"
    out_dir="$project_dir/data/raw/$genome_id"
    mkdir -p "$out_dir"
    echo "source: $folder_url"
    checksums="$(fetch_text "$folder_url/md5checksums.txt")"

    for suffix in $wanted; do
        # NCBI file names: <folder name>_genomic.fna.gz etc.; annotation_hashes.txt has no prefix
        case "$suffix" in
            _*) file_name="$(basename "$folder_url")$suffix" ;;
            *) file_name="$suffix" ;;
        esac
        # md5checksums.txt lines: "<md5>  ./<file name>"
        expected_md5="$(echo "$checksums" | awk -v f="./$file_name" '$2 == f {print $1}')"
        if [ -z "$expected_md5" ]; then
            case "$suffix" in
                *.txt) echo "WARNING: $genome_id: $file_name is not on NCBI; skipped"; continue ;;
                *) echo "ERROR: $genome_id: $file_name is not on NCBI ($folder_url)"; exit 1 ;;
            esac
        fi
        download_checked "$genome_id" "$folder_url/$file_name" "$out_dir/$file_name" "$expected_md5"
    done

    # The query assembly is used unpacked from CRHOM_GENOME_FA (the .gz stays in data/raw as received)
    if [ "$role" = "query" ]; then
        mkdir -p "$(dirname "$CRHOM_GENOME_FA")"
        gzip -dc "$out_dir/$(basename "$folder_url")_genomic.fna.gz" > "$CRHOM_GENOME_FA.part"
        mv "$CRHOM_GENOME_FA.part" "$CRHOM_GENOME_FA"
        echo "unpacked query assembly: $CRHOM_GENOME_FA (md5 $(md5_of "$CRHOM_GENOME_FA"))"
    fi
done < <(awk -F'\t' 'NR > 1 {print $1 "\t" $3 "\t" $4}' "$project_dir/metadata/genomes.tsv")

# ---------------------------------------------------------------------------------------------------------------
step "BUSCO lineage"
lineage="$(awk '/^busco:/ {in_busco = 1; next} /^[^ #]/ {in_busco = 0} in_busco && $1 == "lineage:" {print $2}' \
    "$project_dir/config/params.yaml")"
echo "lineage (config/params.yaml): $lineage"
if [ -f "$BUSCO_DOWNLOADS_DIR/lineages/$lineage/dataset.cfg" ]; then
    echo "exists, skipped: $BUSCO_DOWNLOADS_DIR/lineages/$lineage"
else
    # file_versions.tsv lines: <lineage> <date> <md5 of the archive> <domain> lineages
    versions="$(fetch_text "$BUSCO_DATA/file_versions.tsv")"
    version_line="$(echo "$versions" | awk -v l="$lineage" '$1 == l')"
    if [ -z "$version_line" ]; then
        echo "ERROR: lineage $lineage is not in $BUSCO_DATA/file_versions.tsv"
        exit 1
    fi
    lineage_date="$(echo "$version_line" | awk '{print $2}')"
    lineage_md5="$(echo "$version_line" | awk '{print $3}')"
    archive_name="$lineage.$lineage_date.tar.gz"
    mkdir -p "$BUSCO_DOWNLOADS_DIR/archives"
    download_checked "busco" "$BUSCO_DATA/lineages/$archive_name" "$BUSCO_DOWNLOADS_DIR/archives/$archive_name" \
        "$lineage_md5"
    # Unpack into a temporary folder first, so an interrupted unpack never looks like a finished lineage
    rm -rf "$BUSCO_DOWNLOADS_DIR/lineages/$lineage.unpacking"
    mkdir "$BUSCO_DOWNLOADS_DIR/lineages/$lineage.unpacking"
    tar -xzf "$BUSCO_DOWNLOADS_DIR/archives/$archive_name" -C "$BUSCO_DOWNLOADS_DIR/lineages/$lineage.unpacking"
    mv "$BUSCO_DOWNLOADS_DIR/lineages/$lineage.unpacking/$lineage" "$BUSCO_DOWNLOADS_DIR/lineages/$lineage"
    rmdir "$BUSCO_DOWNLOADS_DIR/lineages/$lineage.unpacking"
    echo "unpacked: $BUSCO_DOWNLOADS_DIR/lineages/$lineage (version $lineage_date)"
fi

# ---------------------------------------------------------------------------------------------------------------
step "OMAmer database"
omamer_name="$(basename "$OMAMER_DB")"
if [ -f "$OMAMER_DB" ]; then
    echo "exists, skipped: $OMAMER_DB"
else
    # The md5 Zenodo publishes for each file of the record
    omamer_md5="$(fetch_text "https://zenodo.org/api/records/$OMAMER_ZENODO_RECORD" | python3 -c '
import json, sys
name = sys.argv[1]
record = json.load(sys.stdin)
for entry in record["files"]:
    if entry["key"] == name:
        print(entry["checksum"].replace("md5:", ""))
' "$omamer_name")"
    if [ -z "$omamer_md5" ]; then
        echo "ERROR: $omamer_name is not in Zenodo record $OMAMER_ZENODO_RECORD"
        exit 1
    fi
    download_checked "omamer" "https://zenodo.org/records/$OMAMER_ZENODO_RECORD/files/$omamer_name?download=1" \
        "$OMAMER_DB" "$omamer_md5"
fi

status="OK"
current_step="done"
echo
echo "download_data.sh finished $(date)"
