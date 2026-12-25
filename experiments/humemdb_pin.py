"""The one HumemDB version every lane's HumemDB class runs (humemai/mmdbbench#788): a release from PyPI, never a branch. Moving to a later release is a change of `VERSION` here and nothing else."""

VERSION = "0.6.0"  # published 2026-12-25: DuckDB is inside the package and on by default
REQUIREMENT = f"humemdb=={VERSION}"
