"""STAND-IN for the bindings package in a dry run of this kit. It loads no engine: numpy arrays and counters that answer the calls am.py makes."""
import contextlib
import json
import os
import shutil

import numpy as np

__backend__ = os.environ.get("AM_PKG", "native")
PREFIX = "arcadedb.vectorIndex."


def to_java_float_array(x):
    return np.asarray(x, dtype=np.float32)


class _Rows:
    def __init__(self, rows):
        self.rows = rows

    def to_list(self):
        return self.rows


class _Index:
    def __init__(self, db):
        self.db = db

    def threshold(self):
        s = self.db.settings
        floor, ratio, ceil = self.db.mbr or 100, float(s[PREFIX + "rebuildGraphRatio"]), int(s[PREFIX + "maxPendingMutations"])
        return max(floor, min(int(self.db.graph * ratio), ceil))

    def get_stats(self):
        d = self.db
        busy = d.building > 0
        if busy:
            d.building -= 1
            if d.building == 0:
                d.rebuilds, d.mutations = d.rebuilds + 1, 0
        return {"graphNodeCount": d.graph, "graphState": 1, "graphRebuildCount": d.rebuilds, "asyncRebuildInProgress": int(busy),
                "effectiveMutationsThreshold": self.threshold(), "mutationsSinceRebuild": d.mutations, "deltaVectorsCount": d.mutations,
                "totalVectors": len(d.ids)}

    def get_metadata(self):
        return {"mutations_before_rebuild": self.db.mbr or 100, "quantization": "NONE"}

    def warm_up(self):
        pass

    def build_graph_now(self):
        self.db.graph, self.db.mutations, self.db.rebuilds = len(self.db.ids), 0, self.db.rebuilds + 1


class _DB:
    def __init__(self, path, fresh):
        self.path = path
        self.settings = {PREFIX + "graphBuildParallelism": 0, PREFIX + "rebuildGraphRatio": 0.2, PREFIX + "maxDeltaScanRatio": 1.0,
                         PREFIX + "maxPendingMutations": 50000}
        self.ids, self.vecs, self.mbr, self.graph = [], [], 0, 0
        self.mutations = self.rebuilds = self.building = 0
        if not fresh:
            z = np.load(os.path.join(path, "db.npz"))
            self.ids, self.vecs, self.mbr, self.graph = list(z["ids"]), list(z["vecs"]), int(z["mbr"]), int(z["graph"])
        self.fresh = fresh
        self.schema = self
        self.index = _Index(self)

    def get_vector_index(self, *_):
        return self.index

    def query(self, _lang, sql, *args):
        if "version()" in sql:
            return _Rows([{"v": f"0.0.0 (build {os.environ.get('AM_ENGINE_BUILD', 'standin')}/0/main)"}])
        if "schema:database" in sql:
            return _Rows([{"settings": [{"key": k, "value": v} for k, v in self.settings.items()]}])
        sims = np.asarray(self.vecs, dtype=np.float32) @ args[0]
        top = np.argsort(-sims)[:10]
        return _Rows([{"id": int(self.ids[i])} for i in top])

    def command(self, _lang, sql, *args):
        if sql.startswith("ALTER DATABASE"):
            key, value = sql.split("`")[1], sql.split("`")[2].strip()
            self.settings[key] = value
            return _Rows([{"newValue": value}])
        if sql.startswith("INSERT INTO Memory"):
            self.ids.append(args[0])
            self.vecs.append(np.asarray(args[1], dtype=np.float32))
            self.mutations += 1
            if self.building == 0 and self.mutations >= self.index.threshold():
                self.building = 2
        elif "LSM_VECTOR METADATA" in sql:
            self.mbr = int(json.loads(sql.split("METADATA", 1)[1]).get("mutationsBeforeRebuild", 0))
            self.graph = len(self.ids)

    def insert_many(self, _type, rows):
        for r in rows:
            self.ids.append(r["id"])
            self.vecs.append(np.asarray(r["embedding"], dtype=np.float32))

    def count_type(self, _):
        return len(self.ids)

    def transaction(self):
        return contextlib.nullcontext()

    def close(self):
        if self.fresh:
            os.makedirs(self.path, exist_ok=True)
            np.savez(os.path.join(self.path, "db.npz"), ids=np.asarray(self.ids), vecs=np.asarray(self.vecs, dtype=np.float32), mbr=self.mbr, graph=self.graph)


def create_database(path):
    shutil.rmtree(path, ignore_errors=True)
    return _DB(path, True)


def open_database(path):
    return _DB(path, False)
