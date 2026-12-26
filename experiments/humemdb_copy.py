"""The DuckDB copy HumemDB may keep beside its database file (`<file>-duckdb*`, on by default since 0.6.0), as a figure of its own on a HumemDB row (humemai/mmdbbench#1017).

A timed read of HumemDB may be answered by SQLite or by that copy, and the lanes do not record which (0.7.0 names it, `cursor.engine` and `result.engine`). The copy is built while a cell reads, so it is not in the
disk of the built store (`disk_bytes`): `copy_bytes` lists it separately. Read after the last query and the close of the engine, never inside a timed part.
"""

import os

import memory_peak


def copy_bytes(run_dir):
    """Bytes allocated on disk by every `<file>-duckdb*` under the run's folder; 0 when there is none, None when one of them cannot be read."""

    def fail(e):
        raise e

    total = 0
    try:
        walked = list(os.walk(run_dir, onerror=fail))
    except OSError:
        return None
    for root, dirs, files in walked:
        if "-duckdb" in os.path.relpath(root, run_dir):
            continue  # inside a folder that is counted whole
        for name in [n for n in dirs + files if "-duckdb" in n]:
            size = memory_peak.disk_bytes(os.path.join(root, name))
            if size is None:
                return None
            total += size
    return total
