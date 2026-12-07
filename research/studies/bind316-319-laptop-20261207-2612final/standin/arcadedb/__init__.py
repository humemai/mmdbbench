"""A stand-in for the arcadedb package, for the dry run of this kit only. It runs no engine and measures nothing.

It keeps rows in memory, answers the few queries cell.py issues, takes the same two load routes by name (graph_batch for the released
wheel, the columnar entry for the new one) and appends to a fake write-ahead log file when the route would write one.
KIT_STANDIN="UNIT ARM" says which wheel to imitate.
"""
import collections
import os
import re
import sys
import time

_UNIT, _ARM = os.environ["KIT_STANDIN"].split()
__backend__ = "jvm" if _UNIT == "j1m" else "native"
__version__ = "0.0.standin"
_NEW = _UNIT == "d316" or _ARM == "B"


class _Result:
    def __init__(self, rows):
        self._rows = rows

    def to_list(self):
        return self._rows


class _Parallel:
    def get_parallel_level(self):
        return 2


class _GraphBatch:
    def __init__(self, db, use_wal=False, **_):
        self.db, self.use_wal = db, use_wal

    def close(self):
        pass


class Database:
    def __init__(self, path):
        os.makedirs(path)
        self.path = path
        self.types = collections.defaultdict(list)

    def command(self, language, text):
        return None

    def async_executor(self):
        return _Parallel()

    def close(self):
        pass

    def graph_batch(self, **options):
        return _GraphBatch(self, **options)

    def _log(self, rows):
        with open(os.path.join(self.path, "txlog_0.wal"), "ab") as f:
            f.write(b"x" * rows)

    def _store(self, type_name, table):
        columns = {name: table[name] for name in table}
        names = list(columns)
        self.types[type_name].extend(dict(zip(names, row)) for row in zip(*(columns[n] for n in names)))

    def _load(self, type_name, data, vertex):
        n = len(next(iter(data.values())))
        time.sleep(0.001 + n * 2e-8)
        if vertex and not _NEW:
            batch = self.graph_batch()
            if batch.use_wal:
                self._log(n)
            batch.close()
        else:
            if __backend__ == "native":
                from arcadedb._native.bulk import insert_columns_fast

                insert_columns_fast(self, type_name, data, 10_000)
            else:
                self.insert_columns(type_name, data)
            self._log(n)
        self._store(type_name, data)
        return n

    def insert_columns(self, type_name, columns, **_):
        return len(next(iter(columns.values())))

    def insert_arrow(self, type_name, table, batch_size=10_000):
        data = {name: table.column(name).to_pylist() for name in table.column_names}
        return self._load(type_name, data, type_name.startswith(("Product", "Article")))

    def insert_dataframe(self, type_name, frame):
        return self._load(type_name, {c: frame[c].tolist() for c in frame.columns}, True)

    def query(self, language, text):
        if text.startswith("SELECT version()"):
            return _Result([{"v": ("26.12.1" if _NEW else "26.11.1") + " (stand-in)"}])
        m = re.match(r"SELECT count\(\*\) AS n FROM (\w+)$", text)
        if m:
            return _Result([{"n": len(self.types[m.group(1)])}])
        m = re.match(r"SELECT (sum\(.*) FROM (\w+)$", text)
        if m:
            rows = self.types[m.group(2)]
            return _Result([{f"s{i}": sum(r[c] for r in rows) for c, i in re.findall(r"sum\((\w+)\) AS s(\d+)", m.group(1))}])
        m = re.match(r"SELECT (\w+) AS k, count\(\*\) AS n FROM (\w+) GROUP BY \w+$", text)
        if m:
            counts = collections.Counter(r[m.group(1)] for r in self.types[m.group(2)])
            return _Result([{"k": k, "n": n} for k, n in counts.items()])
        m = re.match(r"SELECT (\w+) AS v FROM (\w+) WHERE (\w+) = (\d+)$", text)
        if m:
            prop, type_name, key, value = m.groups()
            return _Result([{"v": r[prop]} for r in self.types[type_name] if r[key] == int(value)])
        print("stand-in: unknown query " + text, file=sys.stderr)
        raise ValueError(text)


def create_database(path):
    return Database(path)
