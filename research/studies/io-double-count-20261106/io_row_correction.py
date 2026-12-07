"""SUPERSEDED 2026-11-06 for the freeze by benchmarks/experiments/io_stat_correction.py (PR #571, with the manifest cutoff); kept as the original scratch helper.

Correction rule for rows written before the io.stat double-count fix (issue #555). Pure functions, no file reads or writes.

Cause: runner.read_io_stat (and memory_probe.parse_io_stat) summed every device line of the container's cgroup v2 io.stat. On the
mini the file lists 259:0 (NVMe) and 252:0 (device-mapper device stacked on it) with identical bytes, plus a negligible 8:0, so every
io_* figure recorded is 2X plus a negligible term. Corrected value = recorded / 2.

Applies to rows with bench_host == "mini" (the row field is `bench_host`, not `host`) (the stack is confirmed from the real io.stat in
repros/resource-profile-20261106/fixtures/mini-20261106/cgroup-files.txt). It does NOT apply to rows written at or after the fix
commit (see README for the SHA once landed on main) and is NOT confirmed for the laptop (its sysfs shows the same dm-over-NVMe
layout, but no container io.stat from the laptop was read, so the default does not touch laptop rows).

Usage from a script:  from io_row_correction import corrected_row;  fixed = corrected_row(row)   # returns a NEW dict
"""
import re

# every field the harness derives from io.stat: io_read_mib, io_write_mib, io_{read,write}_mib_sum, {client,server,server_container,
# sidecar_<name>}_io_{read,write}_mib, and the memory probe's io_<phase>_{read,write}_mib
IO_FIELD = re.compile(r"^(?:.+_)?io_(?:read|write)_mib(?:_sum)?$|^io_[a-z_]+_(?:read|write)_mib$")
STACKED_HOSTS = ("mini",)


def is_io_field(name):
    return bool(IO_FIELD.match(name))


def corrected_row(row, hosts=STACKED_HOSTS, fixed=False):
    """Copy of `row` with every io_* figure halved when the row ran on a stacked-device host and predates the fix.

    `fixed=True` marks a row the caller knows was written by the fixed harness: returned unchanged.
    Values are rounded to 0.05 MiB (the exact half of a 0.1-quantised record); None and non-numbers pass through.
    """
    out = dict(row)
    if fixed or row.get("bench_host") not in hosts:
        return out
    for k, v in row.items():
        if is_io_field(k) and isinstance(v, (int, float)) and not isinstance(v, bool):
            out[k] = round(v / 2, 2)
    return out


if __name__ == "__main__":
    r = {"bench_host": "mini", "io_write_mib": 16590.4, "io_read_mib": 0.0, "io_write_mib_sum": 16590.4, "io_load_write_mib": 100.0,
         "server_io_write_mib": 8.0, "peak_mib": 123.0, "wall_s": 9.0}
    c = corrected_row(r)
    assert c["io_write_mib"] == 8295.2 and c["io_write_mib_sum"] == 8295.2 and c["io_load_write_mib"] == 50.0
    assert c["server_io_write_mib"] == 4.0 and c["peak_mib"] == 123.0 and c["wall_s"] == 9.0
    assert corrected_row(dict(r, bench_host="laptop")) == dict(r, bench_host="laptop") and corrected_row(r, fixed=True) == r
    assert r["io_write_mib"] == 16590.4
    assert not any(is_io_field(k) for k in ("ingest_mib", "diode_mib", "peak_mib", "disk_load_mib", "io_mib_wait"))
    print("ok")
