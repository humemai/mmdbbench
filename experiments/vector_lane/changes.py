"""`changing_top10` (humemai/mmdbbench#907): one client adds, replaces, and deletes vectors between searches, on the store that the unfiltered text embedding cell has
just loaded and searched. No second load. The cell's own row is written before this starts; this is a second row in its own file (`changes_rows.jsonl`), so nothing
that reads the runs of the lane reads it as a run of the cell.

One list of operations, the same for every database (seeded): 10,000 adds, 10,000 replaces, 5,000 deletes, 5,000 searches, mixed. It ends early after `CAP_S`, and
the row says how many ran. The list does not grow with the data set: only the loaded store does. New and replacing vectors are the real rows of the base file after
the loaded ones where the file has them, otherwise a seeded perturbation of a loaded row. Each
database writes in the form its vendor documents (`FORMS`), one operation per request or transaction, in the class the cell runs in; what it maintains by itself stays
on, and nothing is run by hand. The answers are scored after the clock against the rows that were live at that search.
"""

import json
import os
import random
import re
import time

import memory_peak  # noqa: E402
import numpy as np

from . import containers, datasets, limits, scoring
from .engines import container_of

WORKLOAD = "changing_top10"
DATASETS = {"cohere1m", "cohere10m", "caselaw1536"}
SEED = 907
COUNTS = {"add": 10_000, "replace": 10_000, "delete": 5_000, "search": 5_000}
CAP_S = 300  # the timed operations of one run
MARGIN_S = 60  # what the cell needs besides them (the preparation and the scoring): with less than CAP_S + MARGIN_S of the cell's limit left, it does not run
SMOKE_DIVISOR, SMOKE_CAP_S = 10, 60  # a smoke runs a tenth of the list
NOISE = 0.3  # the length of the noise added to a unit vector: cosine about 0.96 to the row it was made from
SCORE_BLOCK = 250  # searches scored together
COPIED = (  # the columns of the cell's row that say what ran
    "lane backend dataset scale rep mode run job role exec_id modality mixed_pass harness_commit host mem_cap cpus_ok cell_cores cell_cpus n "
    "engine_version engine_backend container_image durability_class_engine operating_breadth breadth_kind budget_shared"
).split()
LINE = (  # what a run prints of its second row
    "backend workload outcome ops_run stopped_by failed_op failed_kind failed_id failed_query recall10 deleted_rows_returned rows_expected rows_after "
    "add_p50_ms replace_p50_ms delete_p50_ms search_p50_ms error reason"
).split()


def wanted(spec, row):
    """The unfiltered text embedding cell, when its search gave answers (the effort it chose is the one the changes are searched with)."""
    return spec.id in DATASETS and row.get("outcome") in ("reached", "not reached")


def make_ops(n, n_queries, counts=COUNTS, seed=SEED):
    """The list: (kind, id, ref). `ref` of a search is the query, of an add or a replace the number of the new vector, of a delete None. Also returns, per new
    vector, the loaded row it is made from (a replacement keeps to the row its id came from). Ids of added rows are n, n+1, ...; a delete or a replace picks a row
    that is live at that point."""
    rng = random.Random(seed)
    kinds = [k for k, c in counts.items() for _ in range(c)]
    rng.shuffle(kinds)
    live, sources, origin = list(range(n)), [], {}
    ops, next_id, searches = [], n, 0
    for kind in kinds:
        if kind == "search":
            ops.append((kind, None, searches % n_queries))
            searches += 1
            continue
        if kind == "add":
            ident, src = next_id, rng.randrange(n)
            next_id += 1
            origin[ident] = src
            live.append(ident)
        else:
            at = rng.randrange(len(live))
            ident = live[at]
            src = origin.get(ident, ident)
            if kind == "delete":
                live[at] = live[-1]
                live.pop()
                ops.append((kind, ident, None))
                continue
        ops.append((kind, ident, len(sources)))
        sources.append(src)
    return ops, np.array(sources, dtype=np.int64)


def new_vectors(base, sources, after=None, seed=SEED, *, keep_length=False):
    """(vectors, where they are from). `after`: real rows that were not loaded, used when there are enough of them."""
    m = len(sources)
    if after is not None and len(after) >= m:
        return np.array(after[:m], dtype=np.float32), "the rows of the base file after the loaded ones"
    rng = np.random.default_rng(seed)
    noise = rng.standard_normal((m, base.shape[1]), dtype=np.float32)
    noise *= NOISE / np.linalg.norm(noise, axis=1, keepdims=True)
    order = np.argsort(sources)  # read the mapped base in file order
    out = np.empty_like(noise)
    out[order] = np.asarray(base[sources[order]], dtype=np.float32)
    if keep_length:
        lengths = np.linalg.norm(out, axis=1, keepdims=True)
        if not np.all(lengths > 0):
            raise ValueError("cosine requires nonzero source rows")
        out /= lengths
    out += noise
    out /= np.linalg.norm(out, axis=1, keepdims=True)
    if keep_length:
        out *= lengths
        return out, f"a seeded angular perturbation (noise {NOISE} on the unit direction, source length restored)"
    return out, f"a seeded perturbation (noise of length {NOISE}, then unit length) of a loaded row"


def rows_after(spec, data_root, ds, n_new):
    """The real rows after the loaded ones in the base file, or None when it holds fewer than `n_new` of them."""
    if spec.fmt != "bigann" or ds.gt_source != "published":
        return None
    path = os.path.join(data_root, spec.base)
    have = datasets.rows_in_file(path, spec.dim, strict=False)
    if have < ds.n_base + n_new:
        return None
    return datasets.open_rows(path, spec.dim, ds.n_base + n_new, strict=False)[ds.n_base :]


# the documented writes of each database: prepare() before the clock, then add(id, v), replace(id, v), delete(id)
class _Writer:
    def __init__(self, e):
        self.e = e

    def prepare(self):
        pass


class _Arcade(_Writer):
    """https://docs.arcadedb.com/arcadedb/reference/sql (INSERT, UPDATE, DELETE); a record is found by `vid`, which needs an index (made before the clock)."""

    INDEX = "CREATE INDEX ON Article (vid) UNIQUE"

    def prepare(self):
        self.served = hasattr(self.e, "_sql")
        self._run(self.INDEX)

    def _run(self, sql, **params):
        """`params` in the order they stand in `sql`: the embedded call takes them by position, the HTTP call by name."""
        if "vec" in params:
            conv = None if self.served else getattr(self.e._a, "to_java_float_array", None)
            params["vec"] = conv(params["vec"]) if conv else params["vec"].tolist()
        if self.served:
            self.e._sql(sql, params)
            return
        with self.e.db.transaction():
            self.e.db.command("sql", re.sub(r":\w+", "?", sql), *params.values())

    def add(self, ident, vec):
        self._run("INSERT INTO Article SET vid = :vid, embedding = :vec", vid=ident, vec=vec)

    def replace(self, ident, vec):
        self._run("UPDATE Article SET embedding = :vec WHERE vid = :vid", vec=vec, vid=ident)

    def delete(self, ident):
        self._run("DELETE FROM Article WHERE vid = :vid", vid=ident)


class _SqliteVec1(_Writer):
    """https://sqlite.org/vec1doc.html (INSERT, UPDATE, DELETE on the virtual table); the plain table and the index change in one transaction."""

    def prepare(self):
        self.cx = self.e.cx

    def add(self, ident, vec):
        with self.cx:
            self.cx.execute("INSERT INTO vec (id, embedding) VALUES (?, ?)", (ident, vec.tobytes()))
            self.cx.execute("INSERT INTO v (rowid, vector) VALUES (?, ?)", (ident, vec.tobytes()))

    def replace(self, ident, vec):
        with self.cx:
            self.cx.execute("UPDATE vec SET embedding = ? WHERE id = ?", (vec.tobytes(), ident))
            self.cx.execute("UPDATE v SET vector = ? WHERE rowid = ?", (vec.tobytes(), ident))

    def delete(self, ident):
        with self.cx:
            self.cx.execute("DELETE FROM vec WHERE id = ?", (ident,))
            self.cx.execute("DELETE FROM v WHERE rowid = ?", (ident,))


class _HumemDB(_Writer):
    """https://github.com/humemai/humemdb/blob/main/docs/cypher.md#full-text-and-vector-indexes (triggers keep the vector index in step with SQL writes)."""

    def prepare(self):
        self.cx = self.e.cx

    def add(self, ident, vec):
        self.cx.execute("INSERT INTO vec (id, embedding) VALUES (?, ?)", (ident, vec.tobytes()))

    def replace(self, ident, vec):
        self.cx.execute("UPDATE vec SET embedding = ? WHERE id = ?", (vec.tobytes(), ident))

    def delete(self, ident):
        self.cx.execute("DELETE FROM vec WHERE id = ?", (ident,))


class _Surreal(_Writer):
    """https://surrealdb.com/docs/surrealql/statements/create , /update and /delete, on the record id."""

    def prepare(self):
        from surrealdb import RecordID

        self.rid = lambda ident: RecordID(self.e.TABLE, ident)

    def add(self, ident, vec):
        self.e.q("CREATE $r SET embedding = $v RETURN NONE", {"r": self.rid(ident), "v": vec.tolist()})

    def replace(self, ident, vec):
        self.e.q("UPDATE $r SET embedding = $v RETURN NONE", {"r": self.rid(ident), "v": vec.tolist()})

    def delete(self, ident):
        self.e.q("DELETE $r", {"r": self.rid(ident)})


class _PgVector(_Writer):
    """https://github.com/pgvector/pgvector#storing (INSERT, UPDATE, DELETE); autovacuum as shipped."""

    def prepare(self):
        self.cx = self.e.cx

    def _run(self, sql, params):
        with self.cx.cursor() as c:
            c.execute(sql, params)

    def add(self, ident, vec):
        self._run("INSERT INTO t (id, embedding) VALUES (%s, %s)", (ident, vec))

    def replace(self, ident, vec):
        self._run("UPDATE t SET embedding = %s WHERE id = %s", (vec, ident))

    def delete(self, ident):
        self._run("DELETE FROM t WHERE id = %s", (ident,))


class _Qdrant(_Writer):
    """https://qdrant.tech/documentation/concepts/points/ (upsert and delete points), each waiting for its acknowledgement (`wait=true`)."""

    def add(self, ident, vec):
        from qdrant_client import models as qm

        return self.e.cl.upsert(self.e.COLLECTION, points=[qm.PointStruct(id=ident, vector=vec.tolist())], wait=True)

    replace = add  # the upsert of an existing id replaces its vector

    def delete(self, ident):
        return self.e.cl.delete(self.e.COLLECTION, points_selector=[ident], wait=True)


class _Arango(_Writer):
    """https://docs.arango.ai/arangodb/3.12/develop/http-api/documents/ (create, replace, remove a document by its key)."""

    def prepare(self):
        self.col = self.e.db.collection(self.e.COLLECTION)

    def add(self, ident, vec):
        self.col.insert({"_key": str(ident), "embedding": vec.tolist()}, silent=True)

    def replace(self, ident, vec):
        self.col.replace({"_key": str(ident), "embedding": vec.tolist()}, silent=True)

    def delete(self, ident):
        self.col.delete(str(ident), silent=True)


FORMS = {
    "arcadedb_native": _Arcade,
    "arcadedb_jvm": _Arcade,
    "arcadedb_server": _Arcade,
    "arcadedb_server_native": _Arcade,
    "sqlite_vec1": _SqliteVec1,
    "humemdb": _HumemDB,
    "surrealdb": _Surreal,
    "surrealdb_server": _Surreal,
    "pgvector": _PgVector,
    "qdrant": _Qdrant,
    "arangodb": _Arango,
}


def execute(engine, writer, ops, vectors, queries, cap_s, k=scoring.K, *, failure_row=None):
    """Run the list, one operation at a time, until it ends or `cap_s` has passed. Returns ({kind: seconds of each}, the answers of the searches, operations run).
    Each operation is under the cap of one query, seen from outside (`core.CAP_S`)."""
    core = limits.core
    secs = {kind: [] for kind in COUNTS}
    answers, done = [], 0
    memory_peak.window_mark("start")
    start = time.perf_counter()
    try:
        for kind, ident, ref in ops:
            if time.perf_counter() - start >= cap_s:
                break
            core.arm_cap(core.CAP_S)
            t0 = time.perf_counter()
            try:
                if kind == "search":
                    answers.append(engine.search(queries[ref], k))
                elif kind == "delete":
                    writer.delete(ident)
                else:
                    getattr(writer, kind)(ident, vectors[ref])
                dt = time.perf_counter() - t0
                core.exit_if_late()
            except Exception as exc:
                late = time.perf_counter() - t0 > core.CAP_S
                # The call did not return successfully. A failed reply cannot tell us whether a write committed.
                if failure_row is not None:
                    failure_row.update(ops_run=done, failed_op=done + 1, failed_kind=kind)
                    if kind == "search":
                        failure_row["failed_query"] = ref
                    else:
                        failure_row["failed_id"] = ident
                if late:
                    raise limits.OverCap(
                        f"one operation failed past the cap of {core.CAP_S} s ({type(exc).__name__}: {exc})"
                    ) from exc
                raise
            finally:
                core.disarm_cap()
            if dt > core.CAP_S:
                raise limits.OverCap(f"one operation took {dt:.0f} s, past the cap of {core.CAP_S} s")
            secs[kind].append(dt)
            done += 1
    finally:
        memory_peak.window_mark("end", done)
    return secs, answers, done


def score(base, queries, gt_ids, gt_scores, ops, vectors, answers, tol, k=scoring.K, *, metric="l2sq"):
    """(recall of each search, deleted rows returned, rows live at the end) by the reference metric, against the rows that were live
    when the search ran. The reference top 100 of a query, less the rows changed by then, gives the best loaded rows; new vectors are scored here."""
    n = len(base)
    changed = {}  # id -> number of its new vector, or None: deleted
    alive = np.zeros(len(vectors), dtype=bool)
    where = [i for i, (kind, _, _) in enumerate(ops) if kind == "search"][: len(answers)]
    if metric == "cosine":
        directions = vectors.astype(np.float64)
        directions /= np.maximum(np.linalg.norm(directions, axis=1, keepdims=True), 1e-300)
    elif metric == "l2sq":
        norms = np.einsum("ij,ij->i", vectors, vectors)
    else:
        raise ValueError(f"unsupported update metric {metric}")
    recalls, dead, live = [], 0, n
    block, at = None, 0
    for kind, ident, ref in ops:
        if kind != "search":
            old = changed.get(ident)
            if old is not None:
                alive[old] = False
            changed[ident] = ref
            if ref is not None:
                alive[ref] = True
            live += (kind == "add") - (kind == "delete")
            continue
        if at >= len(where):
            break
        if at % SCORE_BLOCK == 0:
            qs = np.stack([queries[ops[i][2]] for i in where[at : at + SCORE_BLOCK]]).astype(np.float32)
            if metric == "cosine":
                qs = qs.astype(np.float64)
                qs /= np.maximum(np.linalg.norm(qs, axis=1, keepdims=True), 1e-300)
                block = 1.0 - qs @ directions.T
            else:
                block = norms[None, :] + np.einsum("ij,ij->i", qs, qs)[:, None] - 2.0 * (qs @ vectors.T)
        q = queries[ref]
        best = [s for i, s in zip(gt_ids[ref], gt_scores[ref]) if int(i) not in changed][:k]
        if len(best) < k:  # so much of the published top 100 has changed that the loaded rows are scanned
            all_scores = np.concatenate(
                [scoring.exact_scores_matrix(metric, np.asarray(base[s : s + 20_000]), q) for s in range(0, n, 20_000)]
            )
            all_scores[[i for i in changed if i < n]] = np.inf
            best = list(np.sort(all_scores)[:k])
        best = np.sort(np.concatenate([np.asarray(best, dtype=np.float64), block[at % SCORE_BLOCK][alive]]))
        best = best[np.isfinite(best)]
        want = min(k, len(best))
        seen, rows = set(), []
        for v in answers[at]:
            v = int(v)
            new = changed.get(v)
            if (v in changed and new is None) or (v not in changed and not 0 <= v < n):
                dead += 1
            elif v not in seen:
                seen.add(v)
                rows.append(vectors[new] if v in changed else base[v])
        hits = 0
        if rows and want:
            hits = int(np.sum(scoring.exact_scores_matrix(metric, np.stack(rows), q) <= best[want - 1] + tol))
        recalls.append(min(hits, want) / want if want else 1.0)
        at += 1
    return recalls, dead, live


def _fill(out, row, engine, ds, spec, data_root, smoke, cap_s, left_s):
    start = time.monotonic()
    counts = {k: c // SMOKE_DIVISOR for k, c in COUNTS.items()} if smoke else COUNTS
    ops, sources = make_ops(ds.n_base, len(ds.queries), counts)
    vectors, source = new_vectors(
        ds.base, sources, rows_after(spec, data_root, ds, len(sources)), keep_length=spec.similarities
    )
    writer = FORMS[engine.arm](engine)
    t0 = time.perf_counter()
    writer.prepare()
    out.update(
        {
            "prepare_s": time.perf_counter() - t0,
            "new_vectors": source,
            "evaluation_queries": len(ds.queries),
            "score_metric": spec.score_metric,
            "ops_planned": len(ops),
            "op_cap_s": cap_s,
            "write_form_doc": (writer.__doc__ or "").strip(),
        }
    )
    if left_s is not None and left_s - (time.monotonic() - start) < cap_s:
        out.update(outcome="not run", reason="preparation left less than the operation time cap")
        return
    # a server in the test's one container is in this cgroup (`cell.shared_group`)
    meter = memory_peak.start_meter(shared_group=(row["driver_budget"]["group"] if row.get("scoped_server") else None))
    name = container_of(engine)
    if name:
        meter.add_container_name(name)
    meter.reset()
    try:
        secs, answers, done = execute(engine, writer, ops, vectors, ds.queries, cap_s, failure_row=out)
        out.update(meter.cpu_fields())
    finally:
        stopped = meter.stop()
        out.update({k: stopped[k] for k in (*memory_peak.QUOTA_KEYS, "cpu_cores_used_mean")})
        if "server_swap_max_bytes" in stopped:  # this row records the server's memory, so also the swap it could use
            out["server_swap_max_bytes"] = stopped["server_swap_max_bytes"]
    out.update({"ops_run": done, "stopped_by": "the end of the list" if done == len(ops) else "the time cap"})
    for kind, values in secs.items():
        s = scoring.latency_summary(values)
        out.update({f"{kind}_ops": len(values), f"{kind}_p50_ms": s["p50_ms"], f"{kind}_p99_ms": s["p99_ms"]})
    recalls, dead, live = score(
        ds.base, ds.queries, ds.gt_ids, ds.gt_scores, ops[:done], vectors, answers, spec.tol, metric=spec.score_metric
    )
    fifth = max(1, len(recalls) // 5)
    rec = float(np.mean(recalls)) if recalls else None
    out.update(
        {
            "recall10": rec,
            "recall10_first_fifth": float(np.mean(recalls[:fifth])) if recalls else None,
            "recall10_last_fifth": float(np.mean(recalls[-fifth:])) if recalls else None,
            "deleted_rows_returned": dead,
            "rows_expected": live,
            "rows_after": engine.row_count(),
        }
    )
    wrong = dead or out["rows_after"] != live  # a deleted row in an answer, or writes that did not all take effect
    out["outcome"] = "wrong" if wrong else "reached" if rec is not None and rec >= scoring.TARGET else "not reached"


def run(engine, row, ds, spec, data_root, left_s=None):
    """The second row of a cell. `row`: the cell's own row, already written; `ds`: the data set with held-out queries; `left_s`: seconds left of the cell's limit.
    A failure is this row's outcome and never the cell's."""
    smoke = row.get("scale") == "smoke"
    cap_s = SMOKE_CAP_S if smoke else CAP_S
    out = {k: row[k] for k in COPIED if k in row}
    out.update({"workload": WORKLOAD, "cap_phase": "changes", "started_at": time.time(), "error": None})
    if left_s is not None and left_s < cap_s + MARGIN_S:
        out.update(
            {
                "outcome": "not run",
                "reason": f"{left_s:.0f} s of the cell's limit are left, under {cap_s + MARGIN_S} s",
            }
        )
    else:
        limits.core.publish_cap_row(out)  # the supervisor completes this row, not the cell's, if it has to end the run
        try:
            _fill(out, row, engine, ds, spec, data_root, smoke, cap_s, left_s)
        except limits.OverCap as e:
            out.update({"outcome": "over cap", "cap_s": e.cap_s, "error": str(e)})
        except Exception as e:  # noqa: BLE001  a failure is a result
            out.update({"outcome": "error", "error": f"{type(e).__name__}: {e}"})
        if out.get("cpu_meter_error") and out.get("outcome") in ("reached", "not reached"):
            out.update(outcome="error", error=out["cpu_meter_error"])
        if container_of(engine):  # a served engine: its peak with the changes
            out["container_peak_mib"] = memory_peak.container_peak_by_name_mib(engine.name)
            containers.note_oom(
                engine.name
            )  # the cell's row is written already: a kill in the changes goes on this one
            if engine.name in containers.OOM_KILLED and not row.get("server_oom_killed"):
                out["server_oom_killed"] = True
        if row.get("scoped_server"):  # the test's one peak, the changes included
            out["cgroup_peak_mib"] = memory_peak.own_peak_mib()
            if (memory_peak.oom_kill_count() or 0) > 0 and not row.get("server_oom_killed"):
                out["server_oom_killed"] = True
    out["ended_at"] = time.time()
    return out


def path_for(rows_path):
    """`changes_<name>` beside the rows file."""
    return os.path.join(os.path.dirname(rows_path), "changes_" + os.path.basename(rows_path))


def line(row):
    return json.dumps({k: row.get(k) for k in LINE})
