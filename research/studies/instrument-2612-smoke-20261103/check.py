"""Checks the rows of the instrument-2612 smoke (run.sh), stdlib only. Run as: python3 -I check.py out/

Per row, one line: `CHECK ok <cell> <instrument>` or `CHECK FAIL <cell> <instrument>: <reason>`. Exit 1 on any FAIL, on a missing mode, or on no row at all.

File names say what each file was asked for: out/<backend>.2026-12.jsonl (BENCH_INSTRUMENT=2026-12) and out/<backend>.unset.jsonl (variable unset).
The expected instrument is taken from the name, never from the row, so a row that says the wrong thing is a FAIL.
"""
import glob
import json
import os
import re
import sys

PHASES = ("load", "index_build", "warmup", "queries", "idle")   # memory_probe.PHASES at head 4c5764e0a1
_PH = "(?:" + "|".join(PHASES) + ")"
# Copied from test_memory_probe_2612.py (_V12_FIELD): every field name 2026-12 adds. A 2026-11 row has none of them.
V12_FIELD = re.compile(
    rf"^(?:mem_{_PH}_(?:peak_kind|peak_unavailable_reason|peak_upper_mib|peak_sampled_mib|peak_owned_sampled_mib|peak_anon_sampled_mib"
    rf"|peak_shmem_sampled_mib|peak_file_sampled_mib|peak_samples|peak_server_mib|peak_client_mib)"
    rf"|disk_{_PH}_(?:settled|settle_s|note)|phase_{_PH}_probe_s|mem_probe_peak_reset_error|mem_probe_grant)$")
SAMPLED = ("peak_anon_sampled_mib", "peak_shmem_sampled_mib", "peak_file_sampled_mib", "peak_owned_sampled_mib", "peak_sampled_mib")
HOME = os.path.expanduser("~")
# Where a 2026-11 row of the same cell may already exist on this laptop (looked at in this order, newest ts_utc wins). Override: REF_GLOBS=g1:g2.
REF_GLOBS = [
    HOME + "/build-scratch/*/benchmarks/experiments/results/*.jsonl",
    HOME + "/build-scratch/*/results/*.jsonl",
    HOME + "/build-scratch/*/res*/*.jsonl",
    HOME + "/repos/humemai/arcadedb-embedded-python/benchmarks/experiments/results/*.jsonl",
    HOME + "/repos/humemai/arcadedb-embedded-python/benchmarks/experiments/results/*/*.jsonl",
]


def num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def load(out):
    """{(backend, mode): [rows]} from out/<backend>.<mode>.jsonl, and the list of problems with the files themselves."""
    got, bad = {}, []
    for path in sorted(glob.glob(os.path.join(out, "*.jsonl"))):
        m = re.fullmatch(r"(.+)\.(2026-12|unset)\.jsonl", os.path.basename(path))
        if not m:
            bad.append(f"{path}: name is not <backend>.<2026-12|unset>.jsonl")
            continue
        rows = []
        for n, line in enumerate(open(path), 1):
            if line.strip():
                try:
                    rows.append(json.loads(line))
                except ValueError as e:
                    bad.append(f"{path}:{n}: not JSON ({e})")
        got[(m.group(1), m.group(2))] = rows
    return got, bad


def cell_of(row, backend):
    return f"{row.get('lane')}/{row.get('workload')}/{row.get('scale')}/{row.get('backend') or backend}"


def phases_of(row):
    return [p for p in str(row.get("mem_probe_phases") or "").split(",") if p]


def v12_fields(row):
    return sorted(k for k in row if V12_FIELD.match(k))


def check_2612(row):
    why = []
    if row.get("instrument") != "2026-12":
        why.append(f"instrument = {row.get('instrument')!r}, want '2026-12'")
    if row.get("mem_probe_grant") != "ok":
        why.append(f"mem_probe_grant = {row.get('mem_probe_grant')!r}, want 'ok' (helper or sudoers rule not in force)")
    phases = phases_of(row)
    for need in ("load", "idle"):
        if need not in phases:
            why.append(f"mem_probe_phases = {row.get('mem_probe_phases')!r} lacks {need}")
    split = any(f"mem_{p}_server_owned_mib" in row for p in phases)
    for ph in phases:
        if ph not in PHASES:
            why.append(f"unknown phase {ph!r}")
            continue
        if row.get(f"mem_{ph}_peak_kind") != "kernel-reset":
            why.append(f"mem_{ph}_peak_kind = {row.get(f'mem_{ph}_peak_kind')!r}, want 'kernel-reset' "
                       f"(reason: {row.get(f'mem_{ph}_peak_unavailable_reason')!r})")
        peak = row.get(f"mem_{ph}_peak_mib")
        if not (num(peak) and peak > 0):
            why.append(f"mem_{ph}_peak_mib = {peak!r}, want a positive number")
        for side in (("server", "client") if split else ()):
            if not num(row.get(f"mem_{ph}_peak_{side}_mib")):
                why.append(f"mem_{ph}_peak_{side}_mib missing in a client/server cell")
        for suffix in SAMPLED:
            if not num(row.get(f"mem_{ph}_{suffix}")):
                why.append(f"mem_{ph}_{suffix} = {row.get(f'mem_{ph}_{suffix}')!r}, want a number")
        samples = row.get(f"mem_{ph}_peak_samples")
        if not (num(samples) and samples >= 1):
            why.append(f"mem_{ph}_peak_samples = {samples!r}, want >= 1")
        # The sampled values are lower bounds of the kernel watermark (never above it) and owned is part of memory.current.
        smp, own = row.get(f"mem_{ph}_peak_sampled_mib"), row.get(f"mem_{ph}_peak_owned_sampled_mib")
        if num(peak) and num(smp) and smp > peak + 1.0:
            why.append(f"mem_{ph}_peak_sampled_mib {smp} above the kernel peak {peak}")
        if num(own) and num(smp) and own > smp * 1.05 + 1.0:
            why.append(f"mem_{ph}_peak_owned_sampled_mib {own} above memory.current's sampled peak {smp}")
        if not isinstance(row.get(f"disk_{ph}_settled"), bool):
            why.append(f"disk_{ph}_settled = {row.get(f'disk_{ph}_settled')!r}, want true or false (null = the reading failed)")
        ss = row.get(f"disk_{ph}_settle_s")
        if not (num(ss) and ss >= 0):
            why.append(f"disk_{ph}_settle_s = {ss!r}, want a number >= 0")
        if f"disk_{ph}_mib" not in row:
            why.append(f"disk_{ph}_mib missing")
        if f"mem_{ph}_owned_mib" not in row:
            why.append(f"mem_{ph}_owned_mib (the 2026-11 headline) missing")
        if not num(row.get(f"phase_{ph}_probe_s")):
            why.append(f"phase_{ph}_probe_s missing")
    if row.get("mem_probe_peak_kind") != "kernel-reset":
        why.append(f"mem_probe_peak_kind = {row.get('mem_probe_peak_kind')!r}, want 'kernel-reset'")
    if "mem_probe_peak_reset_error" in row:
        why.append(f"mem_probe_peak_reset_error = {row['mem_probe_peak_reset_error']!r}")
    return why


def check_unset(row):
    why = []
    if row.get("instrument") != "2026-11":
        why.append(f"instrument = {row.get('instrument')!r}, want '2026-11'")
    extra = v12_fields(row)
    if extra:
        why.append(f"2026-12-only fields in an unset row: {extra[:6]}{' ...' if len(extra) > 6 else ''}")
    if row.get("mem_probe_peak_kind") != "sampled-0.25s":
        why.append(f"mem_probe_peak_kind = {row.get('mem_probe_peak_kind')!r}, want 'sampled-0.25s'")
    if not phases_of(row):
        why.append("no mem_probe_phases: the 2026-11 probe did not run")
    return why


def find_reference(row, skip_dir):
    """The newest rc=0 2026-11 row with a probe for the same lane, workload and backend on this laptop: (row, path, files looked at)."""
    best, looked = None, 0
    needle = f'"backend": "{row.get("backend")}"'
    seen = set()
    for g in (os.environ.get("REF_GLOBS", "").split(":") if os.environ.get("REF_GLOBS") else REF_GLOBS):
        for path in sorted(glob.glob(g)):
            if path in seen or os.path.abspath(path).startswith(os.path.abspath(skip_dir) + os.sep):
                continue
            seen.add(path)
            looked += 1
            try:
                with open(path) as f:
                    for line in f:
                        if needle not in line or '"2026-11"' not in line:
                            continue
                        try:
                            r = json.loads(line)
                        except ValueError:
                            continue
                        if (r.get("instrument") == "2026-11" and r.get("rc") == 0 and r.get("lane") == row.get("lane")
                                and r.get("workload") == row.get("workload") and r.get("backend") == row.get("backend")
                                and r.get("mem_probe_phases")
                                and (best is None or str(r.get("ts_utc")) > str(best[0].get("ts_utc")))):
                            best = (r, path)
            except OSError:
                continue
    return (best[0], best[1], looked) if best else (None, None, looked)


def main(argv):
    if len(argv) != 2 or not os.path.isdir(argv[1]):
        print("usage: python3 -I check.py out/", file=sys.stderr)
        return 2
    out = argv[1]
    got, bad = load(out)
    fails = 0
    for b in bad:
        print(f"CHECK FAIL {b}")
        fails += 1
    if not got:
        print(f"CHECK FAIL {out}: no rows at all (an empty run is a failed run)")
        return 1
    for backend in sorted({b for b, _ in got}):
        for mode in ("2026-12", "unset"):
            if (backend, mode) not in got:
                print(f"CHECK FAIL {backend} {mode}: no file out/{backend}.{mode}.jsonl")
                fails += 1
    for (backend, mode), rows in sorted(got.items()):
        want = "2026-12" if mode == "2026-12" else "2026-11"
        if len(rows) != 1:
            print(f"CHECK FAIL {backend} {want}: {len(rows)} rows in the file, want exactly 1")
            fails += 1
            continue
        row = rows[0]
        cell = cell_of(row, backend)
        why = []
        if row.get("rc") != 0:
            why.append(f"rc = {row.get('rc')!r}")
        if row.get("backend") != backend:
            why.append(f"row backend {row.get('backend')!r} differs from the file name's {backend!r}")
        notes = []
        if mode == "2026-12":
            why += check_2612(row)
            other = (got.get((backend, "unset")) or [None])[0]
            if other is not None:
                added = set(v12_fields(row))
                mine, theirs = set(row) - added, set(other)
                if mine != theirs:
                    why.append(f"keys beyond the 2026-12 fields differ from this smoke's own unset row: "
                               f"only in 2026-12 {sorted(mine - theirs)[:8]}, only in unset {sorted(theirs - mine)[:8]}")
        else:
            why += check_unset(row)
            ref, rpath, looked = find_reference(row, out)
            if ref is None:
                notes.append(f"no 2026-11 reference row for {cell} on this laptop ({looked} files looked at: {' | '.join(REF_GLOBS)}); "
                             f"the unset row is checked against its 2026-12 sibling instead")
            else:
                same_set, same_order = set(row) == set(ref), list(row) == list(ref)
                if not same_set:
                    why.append(f"key list differs from the 2026-11 row of {ref.get('scale')} in {rpath}: "
                               f"only in unset {sorted(set(row) - set(ref))[:8]}, only in reference {sorted(set(ref) - set(row))[:8]}")
                else:
                    notes.append(f"key set equals the 2026-11 reference (scale {ref.get('scale')}, {rpath}); "
                                 f"order {'equal' if same_order else 'differs'}")
        if why:
            print(f"CHECK FAIL {cell} {want}: " + "; ".join(why))
            fails += 1
        else:
            print(f"CHECK ok {cell} {want}")
        for n in notes:
            print(f"NOTE {cell} {want}: {n}")
        if mode == "2026-12":
            for ph in phases_of(row):
                if row.get(f"disk_{ph}_settled") is False:
                    print(f"NOTE {cell} {want}: disk_{ph}_settled is false ({row.get(f'disk_{ph}_note')})")
    print(f"CHECK summary: {fails} failure(s)")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
