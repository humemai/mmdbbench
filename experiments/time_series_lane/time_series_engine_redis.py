"""Redis TimeSeries in the time-series lane: the engine class `TsRedis` (registered by `time_series_engines.py`, which imports this file at its end; import that, not this file).

What runs
  Redis 8.12.0, the official image pinned by digest (the pin of COMPARATORS.md; it carries the TimeSeries module, which ships at the version of the release and cannot be pinned apart), one container
  per run on a copy of the loaded data volume, `--cpuset-cpus` and `--memory` of the cell, client `redis-py` (RESP2). `maxmemory` is 90 percent of the cap with `noeviction` (a store that evicts would drop points
  without an error), as in the dense lane's Redis class.

How the data is stored
  One TimeSeries key per series and reading: `<measurement>:<tag values joined by |>:<field>` (the host tag first), created with `TS.CREATE` and LABELS `meas`, every tag of the measurement and `field`;
  chunks, encoding, retention and the duplicate policy at the vendor's defaults. Time is the epoch millisecond (the unit the module takes), readings are doubles (the module stores doubles only). A row of
  the lane is read back by joining the series of one tag set on the timestamp.

Bulk load (design 3.0, one load path): `TS.MADD`, one command per reading and chunk of rows (at most 50,000 samples), sent in pipelines without MULTI. The series are created when first seen, inside the
  clock. There is no index step: the labels are indexed by the module.

Durability (design 3.0 and 6.6): `bounded` is `appendonly yes` with `appendfsync everysec`; `strict` is `appendfsync always`. Both are server flags at the start of the container and are read back with `CONFIG GET`.

Queries (RESP2, so replies are lists): one command of the module's range family per query type where the module has one, written with the range options, then `FILTER`, then `GROUPBY ... REDUCE`
  (https://redis.io/docs/latest/commands/ts.mrange/). The window `[start, end)` is `start*1000 .. end*1000-1` because the range is inclusive.
    groupby (single-groupby-*, cpu-max-all-*)  TS.MRANGE ... AGGREGATION max <width> FILTER meas=cpu field=(...) [hostname=(...)] GROUPBY field REDUCE max
    double-groupby-*                           TS.MRANGE ... AGGREGATION avg <width> FILTER meas=cpu field=(...): one series per host and reading
    groupby-orderby-limit                      TS.MREVRANGE - <end> COUNT <limit> AGGREGATION max <width> FILTER meas=cpu field=<m> GROUPBY field REDUCE max
  `high-cpu-*` and `lastpoint` return a row of several readings in the lane's answer, and the module returns one series per reading and has no command that joins series: both are a named `rewrite`.
    mrange_then_fetch   (high-cpu-*)  TS.MRANGE with FILTER_BY_VALUE on `usage_user` finds the (host, time) pairs; TS.MRANGE with FILTER_BY_TS of those times fetches each other reading
    mget_pivot          (lastpoint)   TS.MGET FILTER meas=cpu returns the newest sample of every series; the client puts the readings of one host in one row
  The first form of both (`sql`) states that no single command returns a row of readings, and the lane's qualification then runs the rewrite against the oracle.
"""

import json
import math
import os
import shutil
import subprocess
import time
import uuid

import time_series_engines as te  # noqa: E402
import table_engines as tl  # noqa: E402

data, bc = te.data, te.bc
HOST_COL = te.HOST_COL
REDIS_IMAGE = os.environ.get(
    "TSLANE_REDIS_IMAGE", "redis@sha256:29f0fcb48d8fe958e80767ca3f92d30aae798f940f257764620be3eec1b2fce5"
)
MADD_CHUNK = 50_000
APPENDFSYNC = {bc.BOUNDED: "everysec", bc.STRICT: "always"}  # design 6.6
SEP = "|"


def key_of(meas, tagvals, field):
    return f"{meas}:{SEP.join(tagvals)}:{field}"


def split_key(key):
    k = key.decode() if isinstance(key, bytes) else key
    meas, tagvals, field = k.split(":")
    return meas, tagvals.split(SEP), field


def _eq(label, values):
    values = list(values)
    return f"{label}=({','.join(values)})" if len(values) > 1 else f"{label}={values[0]}"


def _ms(sec):
    return int(sec) * 1000


class TsRedis(te.TsBase, tl.Engine):
    name = "redis"
    klass = "served"
    DESIGN_ROW = "redis"
    IMAGE = REDIS_IMAGE
    CLASS_SETTINGS = {
        bc.BOUNDED: {"appendonly": "yes", "appendfsync": "everysec"},
        bc.STRICT: {"appendonly": "yes", "appendfsync": "always"},
    }
    SCAN_CELLS = {
        "double-groupby-1",
        "double-groupby-5",
        "double-groupby-all",
        "high-cpu-all",
        "groupby-orderby-limit",
        "lastpoint",
    }
    FORMS = {
        "high-cpu-all": ["sql", "mrange_then_fetch"],
        "high-cpu-1": ["sql", "mrange_then_fetch"],
        "lastpoint": ["sql", "mget_pivot"],
    }
    BULK_PATH = "`TS.MADD`, one command per reading and chunk of up to 50,000 samples, in pipelines without MULTI; series created with `TS.CREATE` and LABELS when first seen; no index step"
    WAIT_S = 600

    def __init__(self, cpus="0-5", mem_gb=6, durability=bc.DEFAULT_CLASS, **kw):
        super().__init__(cpus, mem_gb, durability, **kw)
        self.cname = self.run_vol = None
        self.r = None
        self.ndjson_dir = None

    @classmethod
    def unavailable_reason(cls):
        import importlib.util

        if importlib.util.find_spec("redis") is None:
            return "the redis package is not installed in this environment"
        if not shutil.which("docker"):
            return "docker is not available"
        r = subprocess.run(["docker", "image", "inspect", cls.IMAGE], capture_output=True, text=True)
        return None if r.returncode == 0 else f"the image {cls.IMAGE} is not present (docker pull it)"

    def index_plan(self):
        return [
            "no index step: the module indexes the labels of every series (`meas`, the tags, `field`), so (hostname, time) and (time) have no equivalent"
        ]

    def create_indexes(self, schema):
        pass

    def create_schema(self, schema, with_indexes):
        self.schema = schema
        self.r.flushall()
        self.seen = set()

    # -- the container
    def maxmemory(self):
        return int(0.9 * self.mem_gb * 2**30)

    def _start(self, volume):
        cname = f"ts-redis-{uuid.uuid4().hex[:10]}"
        flags = [
            "--appendonly",
            "yes",
            "--appendfsync",
            APPENDFSYNC[self.durability],
            "--dir",
            "/data",
            "--protected-mode",
            "no",
            "--maxmemory",
            str(self.maxmemory()),
            "--maxmemory-policy",
            "noeviction",
        ]
        args = [
            "docker",
            "run",
            *tl.JOB_LABEL,
            "-d",
            "--name",
            cname,
            "--label",
            tl.LABEL,
            "--label",
            tl.RUN_LABEL,
            "--cpuset-cpus",
            self.cpus,
            "--memory",
            tl.docker_memory(self.mem_gb),
            "-v",
            f"{volume}:/data",
            "-p",
            "127.0.0.1::6379",
            self.IMAGE,
            "redis-server",
            *flags,
        ]
        self.cname = cname  # recorded before the container exists, so close() removes it however `docker run -d` ends
        with tl.term_deferred():
            r = subprocess.run(args, capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError("docker run failed: " + r.stderr.strip()[:300])
        self.port = int(tl._sh("docker", "port", cname, "6379/tcp").stdout.split()[0].split(":")[-1])
        import redis

        deadline = time.time() + 300
        while True:
            try:
                cx = redis.Redis(host="127.0.0.1", port=self.port, protocol=2, socket_timeout=3600)
                cx.ping()  # a server that loads its append-only file answers LOADING until it has replayed it
                break
            except redis.exceptions.RedisError:
                if time.time() > deadline:
                    raise RuntimeError(
                        "redis did not start: "
                        + tl._sh("docker", "logs", "--tail", "5", cname, check=False).stderr[-300:]
                    )
                time.sleep(0.3)
        self.r = self.cx = cx

    def _stop(self):
        tl._sh("docker", "stop", "-t", "300", self.cname, check=False)
        tl._sh("docker", "rm", "-f", "-v", self.cname, check=False)

    def _wait_rewrite(self):
        self.r.bgrewriteaof()
        deadline = time.time() + self.WAIT_S
        while True:
            info = self.r.info("persistence")
            if not info["aof_rewrite_in_progress"] and not info.get("aof_rewrite_scheduled"):
                break
            if time.time() > deadline:
                raise RuntimeError("redis: the AOF rewrite did not finish")
            time.sleep(0.05)
        if info["aof_last_bgrewrite_status"] != "ok":
            raise RuntimeError("redis: the AOF rewrite failed")

    # -- load
    def ingest_bulk(self, schema, batches, run_dir):
        r = self.r
        for batch in batches:
            for m, rows in batch.items():
                tags, fields = schema.m[m]
                nt = len(tags)
                if tags[0] != HOST_COL:
                    raise ValueError(f"{m}: the first tag is {tags[0]!r}, the key of a series needs {HOST_COL}")
                for lo in range(0, len(rows), MADD_CHUNK):
                    chunk = rows[lo : lo + MADD_CHUNK]
                    new = []
                    for row in chunk:
                        tv = tuple(str(x) for x in row[:nt])
                        if any(SEP in x or ":" in x for x in tv):
                            raise ValueError(f"{m}: a tag value holds `{SEP}` or `:`, which the key of a series uses")
                        if (m, tv) not in self.seen:
                            self.seen.add((m, tv))
                            new.append(tv)
                    if new:
                        pipe = r.pipeline(transaction=False)
                        for tv in new:
                            for f, _ in fields:
                                pipe.execute_command(
                                    "TS.CREATE",
                                    key_of(m, tv, f),
                                    "LABELS",
                                    "meas",
                                    m,
                                    *[x for kv in zip(tags, tv) for x in kv],
                                    "field",
                                    f,
                                )
                        pipe.execute()
                    pipe = r.pipeline(transaction=False)
                    for j, (f, _) in enumerate(fields):
                        args = []
                        for row in chunk:
                            args += (key_of(m, [str(x) for x in row[:nt]], f), _ms(row[nt]), row[nt + 1 + j])
                        pipe.execute_command("TS.MADD", *args)
                    pipe.execute()
        return {"path": self.BULK_PATH, "batches": len(batches), "index_build_s": 0.0}

    def _series(self, m):
        """{tag values tuple: [field keys]} of a measurement, from the label index."""
        out = {}
        for key in self.r.execute_command("TS.QUERYINDEX", f"meas={m}"):
            _, tv, f = split_key(key)
            out.setdefault(tuple(tv), []).append(f)
        return out

    def counts(self):
        out = {}
        for m, (tags, fields) in self.schema.m.items():
            first = fields[0][0]
            pipe = self.r.pipeline(transaction=False)
            for tv in self._series(m):
                pipe.execute_command("TS.INFO", key_of(m, tv, first))
            n = 0
            for info in pipe.execute():
                d = {(k.decode() if isinstance(k, bytes) else k): v for k, v in zip(info[::2], info[1::2])}
                n += int(d["totalSamples"])
            out[m] = n
        return out

    def state_digests(self):
        out = {}
        for m, (tags, fields) in self.schema.m.items():
            d = data.TableDigest()
            for tv in self._series(m):
                cols = []
                for f, kind in fields:
                    res = self.r.execute_command("TS.RANGE", key_of(m, tv, f), "-", "+")
                    cols.append({int(t): (int(float(v)) if kind == "i" else float(v)) for t, v in res})
                for t in sorted(cols[0]):
                    d.add(tuple(tv) + (t // 1000,) + tuple(c[t] for c in cols))
            out[m] = d.to_json()
        return out

    def load(self, data_dir, store):
        os.makedirs(store, exist_ok=True)
        prep = data.prepare_batches(data.files_of(data_dir), 10_000)
        vol = f"ts_redis_golden_{uuid.uuid4().hex[:8]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, vol)
        t0 = time.time()
        ok = False
        try:
            self._start(vol)
            version = self.r.info("server")["redis_version"]
            self.create_schema(prep[0], with_indexes=False)
            info = self.ingest(prep)
            counts = self.counts()
            self._wait_rewrite()  # the store is rewritten as a snapshot base so that a copy opens without replaying every command
            build = time.time() - t0
            self.r.close()
            self.r = self.cx = None
            self._stop()
            ok = True
        finally:  # a failed load must not leave its container or its volume behind
            if not ok:
                self.r = self.cx = None
                tl._sh("docker", "rm", "-f", "-v", self.cname or "none", check=False)
                tl._sh("docker", "volume", "rm", "-f", vol, check=False)
        with open(os.path.join(store, "store.json"), "w") as fh:
            json.dump({"volume": vol, "image": self.IMAGE}, fh)
        return {
            "build_s": build,
            "rows": counts,
            "volume": vol,
            "bulk_path": info["path"],
            "indexes": self.index_plan(),
            "server_version": version,
        }

    def open(self, store, run_dir, writable):
        self.run_vol = f"ts_redis_run_{uuid.uuid4().hex[:10]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, self.run_vol)
        if not self.fresh:
            vol = json.load(open(os.path.join(store, "store.json")))["volume"]
            r = subprocess.run(
                [
                    "docker",
                    "run",
                    *tl.JOB_LABEL,
                    "--rm",
                    "--label",
                    tl.LABEL,
                    "--label",
                    tl.RUN_LABEL,
                    "--entrypoint",
                    "cp",
                    "-v",
                    f"{vol}:/from:ro",
                    "-v",
                    f"{self.run_vol}:/to",
                    self.IMAGE,
                    "-a",
                    "/from/.",
                    "/to/",
                ],
                capture_output=True,
                text=True,
            )
            if r.returncode:
                raise RuntimeError("clone failed: " + r.stderr.strip()[:300])
        self._start(self.run_vol)
        self.seen = set()

    def close(self):
        try:
            if self.r is not None:
                self.r.close()
        finally:
            self.r = self.cx = None
            if getattr(self, "cname", None):
                tl._sh("docker", "rm", "-f", "-v", self.cname, check=False)
            if getattr(self, "run_vol", None):
                tl._sh("docker", "volume", "rm", "-f", self.run_vol, check=False)

    def version(self):
        mods = {}
        for m in self.r.module_list():
            m = {(k.decode() if isinstance(k, bytes) else k): v for k, v in m.items()}
            n = m.get("name")
            mods[n.decode() if isinstance(n, bytes) else n] = m.get("ver")
        return f"redis {self.r.info('server')['redis_version']} with TimeSeries {mods.get('timeseries')} image {self.IMAGE.split('@')[-1][:19]}"

    # -- durability read-back
    def _cfg(self, k):
        v = self.r.config_get(k)
        v = v.get(k) if isinstance(v, dict) else v
        return v.decode() if isinstance(v, bytes) else v

    def settings(self):
        return {
            "appendonly": self._cfg("appendonly"),
            "appendfsync": self._cfg("appendfsync"),
            "maxmemory": self._cfg("maxmemory"),
            "maxmemory-policy": self._cfg("maxmemory-policy"),
        }

    def expected_settings(self):
        return {**self.CLASS_SETTINGS[self.durability], "maxmemory": self.maxmemory(), "maxmemory-policy": "noeviction"}

    def durability_readback(self):
        s = self.settings()
        return {"appendonly": s["appendonly"], "appendfsync": s["appendfsync"], "class_flag": self.class_flag()}

    run_stats_cgroup = tl.PostgresEngine.run_stats

    def run_stats(self):
        return {**te.TsBase.run_stats(self), **self.run_stats_cgroup()}

    # -- queries
    def _filters(self, field, hosts):
        f = ["FILTER", "meas=cpu", _eq("field", field)]
        if hosts is not None:
            f.append(_eq(HOST_COL, hosts))
        return f

    def _by_field(self, res):
        """A GROUPBY field reply: {field: {bucket ms: value}}."""
        return {
            (k.decode() if isinstance(k, bytes) else k).split("=", 1)[1]: {int(t): float(v) for t, v in samples}
            for k, _labels, samples in res
        }

    def sql(self, qid, binding):
        spec = data.QUERIES[qid]
        kind = spec["kind"]
        mets = list(binding.get("metrics", []))
        if kind in ("high", "last"):
            raise NotImplementedError(
                "the module returns one series per reading and has no command that returns a row of several readings (TS.MRANGE and TS.MGET list the commands)"
            )
        w = spec.get("bucket")
        lo, hi = _ms(binding.get("start", 0)), _ms(binding.get("end", 0)) - 1
        hosts = None if spec["hosts"] == "all" else binding["hosts"]
        if kind == "groupby":
            res = self.r.execute_command(
                "TS.MRANGE",
                lo,
                hi,
                "AGGREGATION",
                "max",
                w * 1000,
                *self._filters(mets, hosts),
                "GROUPBY",
                "field",
                "REDUCE",
                "max",
            )
            by = self._by_field(res)
            return [
                (b // 1000,) + tuple(by[m].get(b) for m in mets)
                for b in sorted(set().union(*[set(by[m]) for m in mets]))
            ]
        if kind == "double":
            res = self.r.execute_command(
                "TS.MRANGE", lo, hi, "AGGREGATION", "avg", w * 1000, *self._filters(mets, None)
            )
            acc = {}
            for key, _labels, samples in res:
                _, tv, f = split_key(key)
                for t, v in samples:
                    acc.setdefault((int(t), tv[0]), {})[f] = float(v)
            return [(b // 1000, h) + tuple(acc[(b, h)].get(m) for m in mets) for b, h in sorted(acc)]
        if kind == "toplimit":
            res = self.r.execute_command(
                "TS.MREVRANGE",
                "-",
                _ms(binding["end"]) - 1,
                "COUNT",
                spec["limit"],
                "AGGREGATION",
                "max",
                w * 1000,
                *self._filters(mets, None),
                "GROUPBY",
                "field",
                "REDUCE",
                "max",
            )
            by = self._by_field(res)
            return [(b // 1000, by[mets[0]][b]) for b in sorted(by[mets[0]], reverse=True)]
        raise ValueError(kind)

    def mrange_then_fetch(self, qid, binding):
        """`high-cpu-*`: the (host, time) pairs above the threshold from one TS.MRANGE with FILTER_BY_VALUE, then every other reading at those times with FILTER_BY_TS."""
        spec = data.QUERIES[qid]
        fields = self.cpu_fields()
        lo, hi = _ms(binding["start"]), _ms(binding["end"]) - 1
        hosts = None if spec["hosts"] == "all" else binding["hosts"]
        first = self.r.execute_command(
            "TS.MRANGE",
            lo,
            hi,
            "FILTER_BY_VALUE",
            repr(math.nextafter(spec["threshold"], math.inf)),
            "inf",
            *self._filters(["usage_user"], hosts),
        )
        hits = {}
        for key, _labels, samples in first:
            _, tv, _f = split_key(key)
            for t, v in samples:
                hits[(tv[0], int(t))] = {"usage_user": float(v)}
        if not hits:
            return []
        times = sorted({t for _, t in hits})
        for f in fields:
            if f == "usage_user":
                continue
            res = self.r.execute_command("TS.MRANGE", lo, hi, "FILTER_BY_TS", *times, *self._filters([f], hosts))
            for key, _labels, samples in res:
                _, tv, _f = split_key(key)
                for t, v in samples:
                    if (tv[0], int(t)) in hits:
                        hits[(tv[0], int(t))][f] = float(v)
        return [(h, t // 1000) + tuple(hits[(h, t)][f] for f in fields) for h, t in sorted(hits)]

    def mget_pivot(self, qid, binding):
        """`lastpoint`: TS.MGET of every series of the cpu measurement (the newest sample of each), the readings of one host put in one row by the client."""
        fields = self.cpu_fields()
        acc = {}
        for key, _labels, sample in self.r.execute_command("TS.MGET", "FILTER", "meas=cpu"):
            _, tv, f = split_key(key)
            if sample:
                acc.setdefault(tv[0], {})[f] = (int(sample[0]), float(sample[1]))
        return [(h, acc[h][fields[0]][0] // 1000) + tuple(acc[h][f][1] for f in fields) for h in sorted(acc)]


te.ENGINES["redis"] = TsRedis
te.STUBS.pop("redis", None)
