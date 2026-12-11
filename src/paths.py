"""Project paths and reference files only.

Reference files are machine-specific: they are read from the environment if set there, otherwise from
`~/refs.env` or the file named by the environment variable REFS_ENV (variable names in `config/refs.example.env`).
"""

import os
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
CONFIG_DIR = PROJECT_DIR / "config"
METADATA_DIR = PROJECT_DIR / "metadata"
DATA_RAW = PROJECT_DIR / "data" / "raw"
DATA_INTERIM = PROJECT_DIR / "data" / "interim"
DATA_PROCESSED = PROJECT_DIR / "data" / "processed"
LOGS_DIR = PROJECT_DIR / "logs"

PARAMS_FILE = CONFIG_DIR / "params.yaml"
CONTAINERS_FILE = CONFIG_DIR / "containers.yaml"
TOOLS_DIR = PROJECT_DIR / "tools"
GENOME_SHEET = METADATA_DIR / "genomes.tsv"
# REFS_ENV can point elsewhere, e.g. in the Mac VM, whose home folder is not the Mac one
REFS_ENV = Path(os.environ.get("REFS_ENV", Path.home() / "refs.env"))


def read_optional_refs(names: list[str]) -> dict[str, str]:
    """Return the values of those reference variables that are set (others are left out).

    A variable set in the environment wins; the others are read from ~/refs.env ($HOME etc. are expanded).

    Used in: read_refs, workflows/Snakefile, workflows/rules/05_lastz_chains.smk
    """
    values = {name: os.environ[name] for name in names if os.environ.get(name)}
    missing = [name for name in names if name not in values]
    if missing and REFS_ENV.exists():
        for line in REFS_ENV.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.removeprefix("export ").strip()
            if key in missing and value.strip():
                values[key] = os.path.expandvars(value.strip().strip("\"'"))
    return values


def read_refs(names: list[str]) -> dict[str, Path]:
    """Return the paths of reference variables (e.g. CRHOM_GENOME_FA).

    Stops with a clear error if a variable is set neither in the environment nor in ~/refs.env.

    Used in: scripts/00_make_mock_data.py, workflows/Snakefile, workflows/rules/02_fcs_gx.smk,
        workflows/rules/08_annotation_qc.smk
    """
    values = read_optional_refs(names)
    missing = [name for name in names if name not in values]
    if missing:
        raise SystemExit(f"Not set in the environment or {REFS_ENV}: {', '.join(missing)}")
    return {name: Path(values[name]) for name in names}
