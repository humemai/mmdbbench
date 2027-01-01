"""Data of the time-series lane: TSBS `devops` data as InfluxDB line protocol, the seeded query bindings, the oracle and the answer comparison (stdlib only).

Layout of a data root (the `inputs.json` manifest lists every file with its bytes and SHA-256, plus the generator record and one order-independent row hash
per table; `check-data` verifies them):

    load/devops_s<scale>.lp.gz   the line protocol of one generator run, one gzip file
    inputs.json                  files, generator record (kind, command line, seed, period, interval, version), rows and row hash per measurement

TWO GENERATORS, ONE FORMAT. The data of the study is the output of the real `tsbs_generate_data` binary (design 3.8: the official generator at a pinned
commit, its full command line, a stated seed). `generate` calls that binary when it is on PATH (or named by `TSBS_GEN`) and records its command line and
the commit the caller states. When it is not on PATH, `generate` writes a STAND-IN: a seeded program in this file that emits the same line protocol with the
same measurements, tags and fields in the same order, one point per host and measurement and interval. The stand-in is NOT the TSBS generator. It has the
same shape (schema, cardinality, point counts, a time-major stream), and different numbers: the value processes are our own random walks, the tag value lists
and the field lists of the eight measurements other than `cpu` are written from memory of the TSBS source and have not been compared with the pinned commit.
A stand-in data root says `kind: standin` in `inputs.json` and in every row, and is never data of a published figure. `shape-check` compares the schema of
any line-protocol file with the one written here, so the first real run shows every difference.

The oracle is plain Python over the same file, so an engine's answer is never compared with another engine's answer.
"""

import bisect
import datetime
import gzip
import hashlib
import json
import math
import os
import random
import re
import shutil
import subprocess

SEED = 20261203  # the lane's own seed: query bindings and the order of runs. The generator's seed is `GEN_SEED`.
GEN_SEED = 123  # design 3.8: the devops use case is generated with --seed=123
TSBS_BINARY = "tsbs_generate_data"
STANDIN_VERSION = "time_series_lane-standin/1"
START = "2026-01-01T00:00:00Z"
END = "2026-01-02T00:00:00Z"  # exclusive, as the generator's --timestamp-end: one day
INTERVAL = "10s"
USE_CASE = "devops"

# Sizes. `small` is the registration's (design 3.8: 100 hosts, one day, 10 s). `smoke` is the tests and the smoke (10 hosts, 10 minutes apart; the 8-host queries need at least 8), `micro` the
# shortest smoke. `K` is the number of bindings of a query type, `batch_points` the points of one batch of the load (TSBS's
# loader default batch size is 10,000).
# The row of design 6.6 that each backend's durability class is read from (`bounded_class.ROWS`).
ENGINE_DESIGN_ROW = {
    "sqlite": "sqlite",
    "duckdb": "duckdb",
    "humemdb": "humemdb",
    "humemdb_server": "humemdb",
    "postgresql": "postgresql",
    "arangodb": "arangodb",
    "arcadedb_embedded": "arcadedb",
    "arcadedb_server": "arcadedb",
    "arcadedb_embedded_native": "arcadedb",
    "arcadedb_server_native": "arcadedb",
    "mongodb": "mongodb",
    "redis": "redis",
    "surrealdb_embedded": "surrealdb_embedded",
    "surrealdb_server": "surrealdb_served",
    "timescaledb": "timescaledb",
}
PROFILES = {
    "small": {"scale": 100, "interval": "10s", "K": 5, "batch_points": 10_000, "append_warm": 20, "append_steps": 1000},
    "smoke": {"scale": 10, "interval": "600s", "K": 2, "batch_points": 500, "append_warm": 3, "append_steps": 30},
    "micro": {"scale": 8, "interval": "3600s", "K": 1, "batch_points": 50, "append_warm": 2, "append_steps": 10},
}
REL_TOL = 1e-8  # design 3.8: averages to eight significant digits; counts and raw readings exact
HOST_TAGS = [
    "hostname",
    "region",
    "datacenter",
    "rack",
    "os",
    "arch",
    "team",
    "service",
    "service_version",
    "service_environment",
]
CPU_FIELDS = [
    "usage_user",
    "usage_system",
    "usage_idle",
    "usage_nice",
    "usage_iowait",
    "usage_irq",
    "usage_softirq",
    "usage_steal",
    "usage_guest",
    "usage_guest_nice",
]

# measurement -> (tags after the host tags, [(field, kind)]). Kinds: walk (int 0..100), pct (float 0..100), counter (int, never decreases), gauge (int
# random walk up to 10**6), const (int, fixed per host). `cpu` is the only measurement the 15 queries read; the others exist so that the load has the
# point count and the width of the TSBS `devops` load (nine measurements). Field lists other than cpu: from memory, see the module note.
MEASUREMENTS = {
    "cpu": ([], [(f, "walk") for f in CPU_FIELDS]),
    "diskio": (
        ["serial"],
        [
            (f, "counter")
            for f in ("reads", "writes", "read_bytes", "write_bytes", "read_time", "write_time", "io_time")
        ],
    ),
    "disk": (
        ["path", "fstype"],
        [
            ("total", "const"),
            ("free", "gauge"),
            ("used", "gauge"),
            ("used_percent", "pct"),
            ("inodes_total", "const"),
            ("inodes_free", "gauge"),
            ("inodes_used", "gauge"),
        ],
    ),
    "kernel": (
        [],
        [
            ("boot_time", "const"),
            ("interrupts", "counter"),
            ("context_switches", "counter"),
            ("processes_forked", "counter"),
            ("disk_pages_in", "counter"),
            ("disk_pages_out", "counter"),
        ],
    ),
    "mem": (
        [],
        [
            ("total", "const"),
            ("available", "gauge"),
            ("used", "gauge"),
            ("free", "gauge"),
            ("cached", "gauge"),
            ("buffered", "gauge"),
            ("used_percent", "pct"),
            ("available_percent", "pct"),
            ("buffered_percent", "pct"),
        ],
    ),
    "net": (
        ["interface"],
        [
            (f, "counter")
            for f in (
                "bytes_sent",
                "bytes_recv",
                "packets_sent",
                "packets_recv",
                "err_in",
                "err_out",
                "drop_in",
                "drop_out",
            )
        ],
    ),
    "nginx": (
        ["port", "server"],
        [(f, "gauge") for f in ("accepts", "active", "handled", "reading", "requests", "waiting", "writing")],
    ),
    "postgresl": (
        [],
        [
            (f, "counter")
            for f in (
                "numbackends",
                "xact_commit",
                "xact_rollback",
                "blks_read",
                "blks_hit",
                "tup_returned",
                "tup_fetched",
                "tup_inserted",
                "tup_updated",
                "tup_deleted",
                "conflicts",
                "temp_files",
                "temp_bytes",
                "deadlocks",
                "blk_read_time",
                "blk_write_time",
            )
        ],
    ),
    "redis": (
        ["port", "server"],
        [
            (f, "gauge")
            for f in (
                "uptime_in_seconds",
                "total_connections_received",
                "expired_keys",
                "evicted_keys",
                "keyspace_hits",
                "keyspace_misses",
                "instantaneous_ops_per_sec",
                "instantaneous_input_kbps",
                "instantaneous_output_kbps",
                "connected_clients",
                "used_memory",
                "used_memory_rss",
                "used_memory_peak",
                "used_memory_lua",
                "rdb_changes_since_last_save",
                "sync_full",
                "sync_partial_ok",
                "sync_partial_err",
                "pubsub_channels",
                "pubsub_patterns",
                "latest_fork_usec",
                "connected_slaves",
                "master_repl_offset",
                "repl_backlog_active",
                "repl_backlog_size",
                "repl_backlog_histlen",
                "mem_fragmentation_ratio",
                "used_cpu_sys",
                "used_cpu_user",
                "used_cpu_sys_children",
                "used_cpu_user_children",
            )
        ],
    ),
}
USE_CASES = {"devops": list(MEASUREMENTS), "cpu-only": ["cpu"]}
REGIONS = [
    "us-east-1",
    "us-west-1",
    "us-west-2",
    "eu-west-1",
    "eu-central-1",
    "ap-southeast-1",
    "ap-northeast-1",
    "ap-southeast-2",
    "ap-northeast-2",
    "sa-east-1",
]
OSES = ["Ubuntu16.04LTS", "Ubuntu15.10", "Ubuntu16.10"]
ARCHES = ["x64", "x86"]
TEAMS = ["SF", "NYC", "LON", "CHI"]
ENVIRONMENTS = ["production", "staging", "test"]
IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


# ---------------------------------------------------------------- time


def parse_iso(s):
    import calendar
    import time as _t

    return calendar.timegm(_t.strptime(s, "%Y-%m-%dT%H:%M:%SZ"))


def parse_interval(s):
    m = re.fullmatch(r"(\d+)(s|m|h)", s)
    if not m:
        raise ValueError(f"interval {s!r}: use <n>s, <n>m or <n>h")
    return int(m.group(1)) * {"s": 1, "m": 60, "h": 3600}[m.group(2)]


# ---------------------------------------------------------------- the stand-in generator


def host_rng(seed, i):
    """One stream per host, so a larger scale only adds hosts: the first N hosts of scale M > N are the hosts of scale N."""
    return random.Random(f"{seed}/{STANDIN_VERSION}/{i}")


def _host_tags(rng, i):
    region = rng.choice(REGIONS)
    dc = region + rng.choice("abcde")[:1]
    return {
        "hostname": f"host_{i}",
        "region": region,
        "datacenter": dc,
        "rack": str(rng.randrange(100)),
        "os": rng.choice(OSES),
        "arch": rng.choice(ARCHES),
        "team": rng.choice(TEAMS),
        "service": str(rng.randrange(20)),
        "service_version": str(rng.randrange(2)),
        "service_environment": rng.choice(ENVIRONMENTS),
    }


def _extra_tag(rng, name):
    return {
        "serial": lambda: str(rng.randrange(10**8, 10**9)),
        "path": lambda: f"/dev/sda{rng.randrange(1, 10)}",
        "fstype": lambda: rng.choice(["ext3", "ext4", "btrfs"]),
        "interface": lambda: f"eth{rng.randrange(4)}",
        "port": lambda: str(rng.randrange(1024, 65536)),
        "server": lambda: f"{name}_{rng.randrange(100)}",
    }


class _Walker:
    """The value process of one field of one host. Ints print with the `i` suffix of line protocol, floats without."""

    def __init__(self, rng, kind):
        self.rng, self.kind = rng, kind
        self.x = {
            "walk": rng.uniform(0, 100),
            "pct": rng.uniform(0, 100),
            "gauge": rng.uniform(0, 10**6),
            "counter": float(rng.randrange(10**6)),
            "const": float(rng.randrange(10**3, 10**9)),
        }[kind]

    def step(self):
        r, k = self.rng, self.kind
        if k == "walk" or k == "pct":
            self.x = min(100.0, max(0.0, self.x + r.uniform(-3, 3)))
        elif k == "gauge":
            self.x = min(1e6, max(0.0, self.x + r.uniform(-1e4, 1e4)))
        elif k == "counter":
            self.x += r.randrange(0, 1000)
        return f"{round(self.x, 2)!r}" if k == "pct" else f"{int(self.x)}i"


def standin_lines(scale, seed, start, end, interval, use_case=USE_CASE):
    """Line-protocol lines in time-major order (every host and measurement at an instant, then the next instant), like the generator's stream."""
    t0, t1, step = parse_iso(start), parse_iso(end), parse_interval(interval)
    meas = USE_CASES[use_case]
    hosts = []
    for i in range(scale):
        rng = host_rng(seed, i)
        ht = _host_tags(rng, i)
        per = []
        for m in meas:
            extra, fields = MEASUREMENTS[m]
            pick = _extra_tag(rng, m)
            tags = dict(ht, **{t: pick[t]() for t in extra})
            head = m + "," + ",".join(f"{k}={tags[k]}" for k in HOST_TAGS + extra)
            per.append((head, [(f, _Walker(rng, kind)) for f, kind in fields]))
        hosts.append(per)
    for t in range(t0, t1, step):
        ts = f" {t * 1_000_000_000}"
        for per in hosts:
            for head, ws in per:
                yield head + " " + ",".join(f"{f}={w.step()}" for f, w in ws) + ts


# ---------------------------------------------------------------- the real binary


def tsbs_binary():
    return os.environ.get("TSBS_GEN") or shutil.which(TSBS_BINARY)


def tsbs_command(binary, scale, seed, start, end, interval, use_case):
    return [
        binary,
        f"--use-case={use_case}",
        f"--seed={seed}",
        f"--scale={scale}",
        f"--timestamp-start={start}",
        f"--timestamp-end={end}",
        f"--log-interval={interval}",
        "--format=influx",
    ]


def write_gz_lines(path, lines):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    n = 0
    with open(path, "wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0, filename="") as gz:
        for ln in lines:
            gz.write(ln.encode() + b"\n" if isinstance(ln, str) else ln.rstrip(b"\n") + b"\n")
            n += 1
    return n


def generate(
    root,
    scale,
    seed=GEN_SEED,
    start=START,
    end=END,
    interval=INTERVAL,
    use_case=USE_CASE,
    tsbs_commit=None,
    standin=False,
    binary=None,
):
    """Write the data root: the line protocol, then the manifest. The real binary is used when it is on PATH (or `TSBS_GEN`), unless `standin` is set. A real
    run needs the pinned commit of the binary (`tsbs_commit`): the design pins the generator by commit, and a record without it is no record."""
    binary = None if standin else (binary or tsbs_binary())
    path = os.path.join(root, "load", f"{use_case}_s{scale}.lp.gz")
    if binary:
        if not tsbs_commit:
            raise SystemExit(
                "a run of the real generator needs --tsbs-commit (the pinned commit of the binary); to write the stand-in say --standin"
            )
        cmd = tsbs_command(binary, scale, seed, start, end, interval, use_case)
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
        write_gz_lines(path, p.stdout)
        if p.wait():
            raise SystemExit(f"{binary} exited with {p.returncode}")
        gen = {"kind": "tsbs", "name": TSBS_BINARY, "commit": tsbs_commit, "command": " ".join(cmd)}
    else:
        write_gz_lines(path, standin_lines(scale, seed, start, end, interval, use_case))
        gen = {
            "kind": "standin",
            "name": STANDIN_VERSION,
            "commit": None,
            "command": "time_series_lane/time_series_cli.py generate --standin "
            + f"--use-case={use_case} --seed={seed} --scale={scale} --timestamp-start={start} --timestamp-end={end} --log-interval={interval}",
            "note": "NOT the TSBS generator: same shape, different numbers; never data of a published figure",
        }
    gen.update(
        {
            "seed": seed,
            "scale": scale,
            "timestamp_start": start,
            "timestamp_end": end,
            "log_interval": interval,
            "use_case": use_case,
        }
    )
    return write_manifest(root, gen)


def adopt(
    root,
    scale,
    src_dir,
    record_path,
    tsbs_commit,
    seed=GEN_SEED,
    start=START,
    end=END,
    interval=INTERVAL,
    use_case=USE_CASE,
):
    """Take the output of the real generator that a data kit already made (`tsbs_result.json` of the kit and its `load/` folder) as this lane's data root,
    without the binary. Refused (SystemExit) unless the record's pinned commit equals `tsbs_commit`, its command equals the one `generate` would run for these
    arguments, and the SHA-256 of the file equals the record's. The file is linked, not copied, and the manifest is written from it as for a generated one."""
    if not tsbs_commit:
        raise SystemExit(
            "adopting the data of the real generator needs --tsbs-commit (the pinned commit): the record's commit must equal it"
        )
    rec = json.load(open(record_path))
    got = (rec.get("build") or {}).get("tsbs_commit")
    if got != tsbs_commit:
        raise SystemExit(f"the record {record_path} was made with tsbs commit {got}, not {tsbs_commit}")
    d = rec["data"]
    want = " ".join(tsbs_command(TSBS_BINARY, scale, seed, start, end, interval, use_case))
    if not d["command"].startswith(want + " |"):
        raise SystemExit(f"the record's command differs from this run's:\n  record {d['command']}\n  wanted {want}")
    name = f"{use_case}_s{scale}.lp.gz"
    if d["file"] != name:
        raise SystemExit(f"the record's file is {d['file']}, this run reads {name}")
    src = os.path.join(src_dir, "load", d["file"])
    if sha256_file(src) != d["gz_sha256"]:
        raise SystemExit(f"{src} differs from the record's SHA-256")
    dest = os.path.join(root, "load", name)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    if os.path.lexists(dest):
        os.remove(dest)
    os.symlink(os.path.abspath(src), dest)
    gen = {
        "kind": "tsbs",
        "name": TSBS_BINARY,
        "commit": tsbs_commit,
        "command": d["command"],
        "adopted_from": os.path.abspath(src_dir),
        "record_sha256": sha256_file(record_path),
        "seed": seed,
        "scale": scale,
        "timestamp_start": start,
        "timestamp_end": end,
        "log_interval": interval,
        "use_case": use_case,
    }
    return write_manifest(root, gen)


# ---------------------------------------------------------------- the readings of the `append` cell (humemai/mmdbbench#908)


def make_append(root, man, steps, binary=None):
    """Write `append/`: the next `steps` time steps after the loaded data, from the same generator, seed and command line run for a longer period. A longer run
    of either generator starts with the bytes of the shorter one; that is checked here line by line against `load/`, and a difference stops the data step.
    Returns the manifest, or `man` unchanged (and no append file) when the data is the real generator's and its binary is not there."""
    g = man["generator"]
    shutil.rmtree(os.path.join(root, "append"), ignore_errors=True)
    step = parse_interval(g["log_interval"])
    t1 = parse_iso(g["timestamp_end"])
    end = datetime.datetime.fromtimestamp(t1 + steps * step, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    args = (g["scale"], g["seed"], g["timestamp_start"], end, g["log_interval"], g["use_case"])
    proc = None
    if g["kind"] == "standin":
        lines = standin_lines(*args)
    else:
        binary = binary or tsbs_binary()
        if not binary:
            print(
                f"no append file: {TSBS_BINARY} is not there (set TSBS_GEN), so the `append` cell of this data root does not run"
            )
            return man
        proc = subprocess.Popen(tsbs_command(binary, *args), stdout=subprocess.PIPE, text=True)
        lines = proc.stdout
    stream = (ln.rstrip("\n") for ln in lines if ln.strip())
    for k, want in enumerate(iter_lines(files_of(root))):
        if next(stream, None) != want.rstrip("\n"):
            raise SystemExit(f"the longer generator run differs from the loaded data at line {k + 1}: no append file")
    name = f"append/{g['use_case']}_s{g['scale']}.lp.gz"
    path = os.path.join(root, name)
    n = write_gz_lines(path, stream)
    if proc and proc.wait():
        raise SystemExit(f"{binary} exited with {proc.returncode}")
    man["files"][name] = {"bytes": os.path.getsize(path), "sha256": sha256_file(path)}
    man["append"] = {"steps": steps, "points": n, "timestamp_end": end}
    with open(os.path.join(root, "inputs.json"), "w") as fh:
        json.dump(man, fh, indent=1, sort_keys=True)
    return man


def read_steps(paths):
    """(schema, [one batch per time step, `{measurement: [rows]}`]) of an append file, in time order."""
    sch, steps, last = Schema(), [], None
    for m, row in read_points(paths, sch):
        t = row[len(sch.m[m][0])]
        if t != last:
            steps.append({})
            last = t
        steps[-1].setdefault(m, []).append(row)
    return sch, steps


# ---------------------------------------------------------------- line protocol


def _unesc_check(line):
    if "\\" in line or '"' in line:
        raise ValueError("line protocol with escapes or string fields is not in the devops data: " + line[:80])


def parse_line(line):
    """(measurement, [(tag, value)], [(field, number)], seconds). Integer fields end in `i`, as in line protocol; time must be whole seconds."""
    _unesc_check(line)
    head, fields, ts = line.rstrip("\n").rsplit(" ", 2)
    parts = head.split(",")
    tags = [tuple(p.split("=", 1)) for p in parts[1:]]
    fl = []
    for kv in fields.split(","):
        k, v = kv.split("=", 1)
        fl.append((k, int(v[:-1]) if v.endswith("i") else float(v)))
    ns = int(ts)
    if ns % 1_000_000_000:
        raise ValueError(f"a timestamp that is not a whole second ({ts}): the tables hold epoch seconds")
    return parts[0], tags, fl, ns // 1_000_000_000


def iter_lines(paths):
    for p in paths:
        with gzip.open(p, "rt") as fh:
            for ln in fh:
                if ln.strip():
                    yield ln


def files_of(root, part="load"):
    d = os.path.join(root, part)
    return sorted(os.path.join(d, f) for f in os.listdir(d) if f.endswith(".lp.gz")) if os.path.isdir(d) else []


class Schema:
    """What the data says about each measurement, from its first line: tag names, then field names with their type (`i` integer, `f` float). Every later
    line must have the same names in the same order: a generator that changes shape fails the load, it is not coerced."""

    def __init__(self):
        self.m = {}

    def see(self, meas, tags, fields):
        names, fl = [k for k, _ in tags], [(k, "i" if isinstance(v, int) else "f") for k, v in fields]
        old = self.m.get(meas)
        if old is None:
            self.m[meas] = (names, fl)
        elif old[0] != names or [k for k, _ in old[1]] != [k for k, _ in fl]:
            raise ValueError(f"{meas}: a line has other tags or fields than the first line of the measurement")
        elif old[1] != fl:  # an integer reading in a float field (or the reverse): the float type wins
            self.m[meas] = (names, [(k, "f" if "f" in (a, b) else "i") for (k, a), (_, b) in zip(old[1], fl)])

    def columns(self, meas):
        tags, fields = self.m[meas]
        return tags + ["time"] + [k for k, _ in fields]

    def to_json(self):
        return {m: {"tags": t, "fields": f} for m, (t, f) in self.m.items()}


def read_points(paths, schema=None, intern=None):
    """(measurement, row) for every point in file order; a row is (tag values..., epoch seconds, field values...). Tag strings are shared between rows."""
    schema = schema if schema is not None else Schema()
    intern = intern if intern is not None else {}
    for ln in iter_lines(paths):
        m, tags, fields, t = parse_line(ln)
        schema.see(m, tags, fields)
        yield m, tuple([intern.setdefault(v, v) for _, v in tags] + [t] + [v for _, v in fields])


def prepare_batches(paths, batch_points):
    """Everything an ingest needs, read BEFORE the clock (as the 26.12 lane did): (schema, batches, counts). A batch is `{measurement: [rows]}` of
    `batch_points` consecutive lines of the file, the unit of one batch of the load (TSBS's loader batches lines the same way)."""
    sch, batches, cur, n, counts = Schema(), [], {}, 0, {}
    intern = {}
    for m, row in read_points(paths, sch, intern):
        cur.setdefault(m, []).append(row)
        counts[m] = counts.get(m, 0) + 1
        n += 1
        if n >= batch_points:
            batches.append(cur)
            cur, n = {}, 0
    if cur:
        batches.append(cur)
    return sch, batches, counts


def canon(row):
    """One spelling of a row for hashing: an integer as digits, a float that holds a whole number as digits, other floats by `repr`."""
    out = []
    for v in row:
        if isinstance(v, float) and v == int(v):
            v = int(v)
        out.append(str(v) if not isinstance(v, float) else repr(v))
    return "|".join(out)


def row_hash(row):
    return int.from_bytes(hashlib.sha256(canon(row).encode()).digest()[:8], "big")


class TableDigest:
    """Count and an order-independent hash (the sum of the row hashes modulo 2**64): thread count and load order cannot matter (design 3.0, determinism 2)."""

    def __init__(self):
        self.n, self.h = 0, 0

    def add(self, row):
        self.n += 1
        self.h = (self.h + row_hash(row)) & 0xFFFFFFFFFFFFFFFF

    def to_json(self):
        return {"rows": self.n, "row_hash": f"{self.h:016x}"}


def table_digests(paths):
    out = {}
    for m, row in read_points(paths):
        out.setdefault(m, TableDigest()).add(row)
    return {m: d.to_json() for m, d in sorted(out.items())}


def rows_digest(rows):
    d = TableDigest()
    for r in rows:
        d.add(r)
    return d.to_json()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def write_manifest(root, generator):
    files = {}
    for p in files_of(root):
        files[os.path.relpath(p, root)] = {"bytes": os.path.getsize(p), "sha256": sha256_file(p)}
    paths = files_of(root)
    sch = Schema()
    digests = {}
    for m, row in read_points(paths, sch):
        digests.setdefault(m, TableDigest()).add(row)
    man = {
        "dataset": "tsbs-devops",
        "files": files,
        "generator": generator,
        "tables": {m: d.to_json() for m, d in sorted(digests.items())},
        "schema": sch.to_json(),
    }
    with open(os.path.join(root, "inputs.json"), "w") as fh:
        json.dump(man, fh, indent=1, sort_keys=True)
    return man


def shape_report(paths):
    """The schema of a line-protocol file and its differences from the stand-in's: what the first real run has to show (a difference is a finding, not an error)."""
    sch = Schema()
    for _ in read_points(paths, sch):
        pass
    mine = {m: (HOST_TAGS + ex, [f for f, _ in fl]) for m, (ex, fl) in MEASUREMENTS.items()}
    diffs = []
    for m in sorted(set(mine) | set(sch.m)):
        if m not in sch.m:
            diffs.append(f"{m}: in the stand-in only")
        elif m not in mine:
            diffs.append(f"{m}: in the file only")
        else:
            t, f = sch.m[m]
            if t != mine[m][0]:
                diffs.append(f"{m}: tags differ: file {t}, stand-in {mine[m][0]}")
            if [k for k, _ in f] != mine[m][1]:
                diffs.append(f"{m}: fields differ: file {[k for k, _ in f]}, stand-in {mine[m][1]}")
    return {"schema": sch.to_json(), "differences": diffs}


# ---------------------------------------------------------------- the oracle's view of the data: cpu per host


def load_cpu(paths):
    """{host: (times, {field: [values]})} for the `cpu` measurement, times in file order (ascending for every host of a generator's stream), and the span."""
    sch = Schema()
    cpu, tmin, tmax = {}, None, None
    for m, row in read_points(paths, sch):
        if m != "cpu":
            continue
        tags, fields = sch.m["cpu"]
        h = row[0]
        t = row[len(tags)]
        ts, cols = cpu.setdefault(h, ([], {k: [] for k, _ in fields}))
        ts.append(t)
        for (k, _), v in zip(fields, row[len(tags) + 1 :]):
            cols[k].append(v)
        tmin, tmax = (t if tmin is None else min(tmin, t)), (t if tmax is None else max(tmax, t))
    for h, (ts, _) in cpu.items():
        if any(b < a for a, b in zip(ts, ts[1:])):
            raise ValueError(f"{h}: times are not ascending")
    return cpu, (tmin, tmax)


# ---------------------------------------------------------------- the 15 query types as logical definitions (design 3.8)

HOUR = 3600
# id -> definition. `group` is the number of the design's table (1 to 6). `metrics`: how many cpu readings, or "all"; `hosts`: how many, or "all"; `hours`: the
# window; `bucket`: seconds of a time bucket; `agg`: max or avg; `compare`: how the answer is compared (`ordered` rows in order, `set` rows by their key columns).
QUERIES = {
    "single-groupby-1-1-1": dict(
        group=2, kind="groupby", metrics=1, hosts=1, hours=1, bucket=60, agg="max", compare="ordered", key=1
    ),
    "single-groupby-1-1-12": dict(
        group=2, kind="groupby", metrics=1, hosts=1, hours=12, bucket=60, agg="max", compare="ordered", key=1
    ),
    "single-groupby-1-8-1": dict(
        group=3, kind="groupby", metrics=1, hosts=8, hours=1, bucket=60, agg="max", compare="ordered", key=1
    ),
    "single-groupby-5-1-1": dict(
        group=2, kind="groupby", metrics=5, hosts=1, hours=1, bucket=60, agg="max", compare="ordered", key=1
    ),
    "single-groupby-5-1-12": dict(
        group=2, kind="groupby", metrics=5, hosts=1, hours=12, bucket=60, agg="max", compare="ordered", key=1
    ),
    "single-groupby-5-8-1": dict(
        group=3, kind="groupby", metrics=5, hosts=8, hours=1, bucket=60, agg="max", compare="ordered", key=1
    ),
    "cpu-max-all-1": dict(
        group=3, kind="groupby", metrics="all", hosts=1, hours=8, bucket=HOUR, agg="max", compare="ordered", key=1
    ),
    "cpu-max-all-8": dict(
        group=3, kind="groupby", metrics="all", hosts=8, hours=8, bucket=HOUR, agg="max", compare="ordered", key=1
    ),
    "double-groupby-1": dict(
        group=4, kind="double", metrics=1, hosts="all", hours=24, bucket=HOUR, agg="avg", compare="set", key=2
    ),
    "double-groupby-5": dict(
        group=4, kind="double", metrics=5, hosts="all", hours=24, bucket=HOUR, agg="avg", compare="set", key=2
    ),
    "double-groupby-all": dict(
        group=4, kind="double", metrics="all", hosts="all", hours=24, bucket=HOUR, agg="avg", compare="set", key=2
    ),
    "high-cpu-all": dict(
        group=5, kind="high", metrics="all", hosts="all", hours=12, compare="set", key=2, threshold=90.0
    ),
    "high-cpu-1": dict(group=5, kind="high", metrics="all", hosts=1, hours=12, compare="set", key=2, threshold=90.0),
    "lastpoint": dict(group=1, kind="last", metrics="all", hosts="all", hours=None, compare="set", key=1),
    "groupby-orderby-limit": dict(
        group=6,
        kind="toplimit",
        metrics=1,
        hosts="all",
        hours=None,
        bucket=60,
        agg="max",
        compare="ordered",
        key=1,
        limit=5,
    ),
}
QUERY_IDS = list(QUERIES)


def metrics_of(q, n_all):
    m = QUERIES[q]["metrics"]
    return n_all if m == "all" else m


def draw_bindings(q, k, scale, t0, t1, step, fields, seed=SEED):
    """The bindings of query type `q`: hosts, readings and window from a seeded stream per type (a stable function of the seed and the type). Windows are
    whole multiples of the log interval after the start of the data and lie inside it (as the generator's random windows). `lastpoint` has no parameters."""
    spec = QUERIES[q]
    rng = random.Random(f"{seed}/{q}")
    if spec["kind"] == "last":
        return [{}]
    out = []
    span = (
        t1 - t0 + step
    )  # the data covers [t0, t1] inclusive at every interval; the window is half open and ends at most one step after the last point
    for _ in range(k):
        b = {}
        n_h = scale if spec["hosts"] == "all" else spec["hosts"]
        if n_h > scale:
            raise SystemExit(f"{q} needs {n_h} hosts and the data has {scale}")
        b["hosts"] = (
            [f"host_{i}" for i in sorted(rng.sample(range(scale), n_h))]
            if spec["hosts"] != "all"
            else [f"host_{i}" for i in range(scale)]
        )
        nm = metrics_of(q, len(fields))
        b["metrics"] = [fields[i] for i in sorted(rng.sample(range(len(fields)), nm))]
        if spec["kind"] == "toplimit":
            lo = t0 + spec["limit"] * max(spec["bucket"], step)  # at least `limit` buckets of data lie before the end
            b["end"] = lo + step * rng.randrange(0, (t1 + step - lo) // step + 1)
        else:
            w = spec["hours"] * HOUR
            if w > span:
                raise SystemExit(f"{q}: a window of {spec['hours']} h does not fit the data ({span} s)")
            b["start"] = t0 + step * rng.randrange(0, (span - w) // step + 1)
            b["end"] = b["start"] + w
        out.append(b)
    return out


def oracle(q, b, cpu, fields):
    """The answer of query type `q` for binding `b` from the cpu series, as a list of tuples. Plain Python; the definitions are the logical ones above."""
    spec = QUERIES[q]
    kind = spec["kind"]
    if kind == "last":
        return sorted((h, ts[-1]) + tuple(cols[f][-1] for f in fields) for h, (ts, cols) in cpu.items())
    if kind in ("groupby", "double"):
        acc = {}
        for h in b["hosts"]:
            ts, cols = cpu[h]
            for i in range(bisect.bisect_left(ts, b["start"]), bisect.bisect_left(ts, b["end"])):
                bk = ts[i] - ts[i] % spec["bucket"]
                key = bk if kind == "groupby" else (bk, h)
                a = acc.get(key)
                if a is None:
                    acc[key] = [[cols[m][i] for m in b["metrics"]], 1]
                elif spec["agg"] == "max":
                    a[0] = [max(x, cols[m][i]) for x, m in zip(a[0], b["metrics"])]
                else:
                    a[0] = [x + cols[m][i] for x, m in zip(a[0], b["metrics"])]
                    a[1] += 1
        out = []
        for key in sorted(acc):
            vals, n = acc[key]
            vals = vals if spec["agg"] == "max" else [v / n for v in vals]
            out.append(((key,) if kind == "groupby" else key) + tuple(vals))
        return out
    if kind == "high":
        out = []
        for h in b["hosts"]:
            ts, cols = cpu[h]
            for i in range(bisect.bisect_left(ts, b["start"]), bisect.bisect_left(ts, b["end"])):
                if cols["usage_user"][i] > spec["threshold"]:
                    out.append((h, ts[i]) + tuple(cols[f][i] for f in fields))
        return sorted(out)
    if kind == "toplimit":
        acc = {}
        for h, (ts, cols) in cpu.items():
            for i in range(bisect.bisect_left(ts, b["end"])):
                bk = ts[i] - ts[i] % spec["bucket"]
                v = cols[b["metrics"][0]][i]
                if bk not in acc or v > acc[bk]:
                    acc[bk] = v
        return [(bk, acc[bk]) for bk in sorted(acc, reverse=True)[: spec["limit"]]]
    raise ValueError(kind)


# ---------------------------------------------------------------- comparison (design 3.8 "Answers", PREREG section 9)


def same(a, b):
    """Integers and readings exactly; an integer and a float of one value are equal; floats within REL_TOL relative (averages: eight significant digits);
    a bool is only equal to a bool; a string only to the same string."""
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if isinstance(a, int) and isinstance(b, int):
            return a == b
        if (
            isinstance(a, float)
            and (math.isnan(a) or math.isinf(a))
            or isinstance(b, float)
            and (math.isnan(b) or math.isinf(b))
        ):
            return False
        return a == b or abs(a - b) <= REL_TOL * max(abs(a), abs(b))
    return a == b


def _tup(r):
    return tuple(r)


def equal(got, want, compare="ordered", key=1):
    """Rows as sequences. `ordered`: same length, same order. `set`: the rows are sorted by their first `key` columns on both sides (the engine's collation and
    row order do not matter) and then compared one by one."""
    g, w = [_tup(r) for r in got], [_tup(r) for r in want]
    if len(g) != len(w):
        return False
    if compare == "set":
        g.sort(key=lambda r: r[:key])
        w.sort(key=lambda r: r[:key])
    return all(len(x) == len(y) and all(same(p, q) for p, q in zip(x, y)) for x, y in zip(g, w))


def answers_sha256(golden):
    return hashlib.sha256(json.dumps(golden, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def draw_params(paths, profile, interval, log=print):
    """Bindings and expected answers of all 15 query types for the data in `paths`. Returns (params, golden): `golden` holds the answers, `params` their SHA-256."""
    cpu, (t0, t1) = load_cpu(paths)
    if not cpu:
        raise SystemExit("the data has no cpu measurement: the 15 queries read it")
    p = PROFILES[profile]
    sch = Schema()
    for _ in read_points(paths[:1], sch):
        break
    fields = [k for k, _ in sch.m["cpu"][1]]
    step = parse_interval(
        interval
    )  # the interval of the data (the manifest's generator record), not the profile's default
    scale = len(cpu)
    params = {"profile": profile, "scale": scale, "t0": t0, "t1": t1, "step": step, "cpu_fields": fields, "seed": SEED}
    golden = {}
    for q in QUERY_IDS:
        bs = draw_bindings(q, p["K"], scale, t0, t1, step, fields)
        params[q] = bs
        golden[q] = [[list(r) for r in oracle(q, b, cpu, fields)] for b in bs]
        log(f"{q}: {len(bs)} bindings, {[len(a) for a in golden[q]]} rows")
    params["answers_sha256"] = answers_sha256(golden)
    return params, golden
