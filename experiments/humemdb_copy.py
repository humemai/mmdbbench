"""The DuckDB copy HumemDB may keep beside its database file (`<file>-duckdb*`, on by default since 0.6.0), as a figure of its own on a HumemDB row (humemai/mmdbbench#1017).

A timed read of HumemDB may be answered by SQLite or by that copy, and the Python package does not say which. The copy is built while a cell reads, so it is not in the
disk of the built store (`disk_bytes`): `copy_bytes` lists it separately. Read after the last query and the close of the engine, never inside a timed part.
"""

import os

import memory_peak


def copy_bytes(run_dir):
    """Bytes allocated on disk by every `<file>-duckdb*` under the run's folder; 0 when there is none."""
    total = 0
    for root, dirs, files in os.walk(run_dir):
        for name in [n for n in dirs + files if "-duckdb" in n]:
            total += memory_peak.disk_bytes(os.path.join(root, name)) or 0
        dirs[:] = [d for d in dirs if "-duckdb" not in d]  # counted whole above
    return total
