"""Build the graph of the cross-model lane: the Caselaw cases joined to the CourtListener citation map (humemai/mmdbbench#342).

Nodes are the Caselaw single-vector rows in the order of the vector lane (row i of `caselaw_base_metadata.jsonl` is vector i), so the first 1,000,000 and the first
3,000,000 rows are the vector lane's small and medium prefixes and the whole 7,414,023 rows its large set. An edge is a citation of the CourtListener citation map,
opinion cites opinion, mapped to case rows through the COLD Cases ids (`id` is the Caselaw case id, `opinions[].opinion_id` the opinion ids of that case), kept when both ends are
in the prefix, with self loops and repeated pairs removed. The edges of every prefix are written as little-endian uint32 pairs (citing row, cited row), sorted by citing row then cited
row, so the bytes depend on nothing but the inputs. `join.json` holds the counts and the SHA-256 of each file; `datasets/manifest.json` pins them (entry `caselaw-courtlistener-join`).

Inputs are the public files of the manifest: `caselaw-aux` (the metadata), `courtlistener` (the citation map) and the 32 parquet parts of `cold-cases`, of which only two columns are read by
HTTP range request (about 90 MB per part). With `--cold-dir` and the local paths of a test, nothing is read from the network.

    uv run --no-project --with pyarrow --with numpy python -I experiments/tools/build_caselaw_join.py --metadata FILE --citations FILE.csv.bz2 --out DIR
    uv run --no-project --with pyarrow --with numpy python -I experiments/tools/build_caselaw_join.py --check ... (the same, then compare with the manifest)
"""

import argparse
import hashlib
import io
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from http.client import HTTPException

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
MANIFEST = os.path.join(REPO, "datasets", "manifest.json")
ID = "caselaw-courtlistener-join"
PREFIXES = (1_000_000, 3_000_000)  # and the whole set, whatever its size
UA = {"User-Agent": "mmdbbench-datasets-check"}


def vector_prefix_range(rows, dim):
    """The HTTP byte range of the first `rows` rows of a fp32 base file with the 8-byte header of the published files (count, dimension, both uint32)."""
    n = 8 + rows * dim * 4
    return f"0-{n - 1}", n


def check_range_response(status, content_range, body, lo, hi):
    """A server may ignore `Range` and return the whole object with status 200: cached as block i, a nonzero block would hand pyarrow bytes from the wrong offset.
    Require 206 and a Content-Range of exactly bytes lo-hi/total; a body of another length than the range is a short read (OSError, so the caller retries)."""
    if status != 206:
        raise ValueError(f"range bytes={lo}-{hi}: status {status}, not 206 (the server ignored the Range header)")
    m = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+|\*)", content_range or "")
    if not m or (int(m.group(1)), int(m.group(2))) != (lo, hi):
        raise ValueError(f"range bytes={lo}-{hi}: Content-Range {content_range!r} does not match")
    if len(body) != hi - lo + 1:
        raise OSError(f"range bytes={lo}-{hi}: {len(body)} bytes received, {hi - lo + 1} expected")


class HttpRange(io.RawIOBase):
    """A read-only file over HTTP range requests with a small block cache, for pyarrow to read the footer and two columns of a parquet file."""

    BLOCK = 4 << 20

    def __init__(self, url, size):
        self.url, self.size, self.pos, self.cache, self.bytes, self.reqs = url, size, 0, {}, 0, 0

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, off, whence=0):
        self.pos = off if whence == 0 else self.pos + off if whence == 1 else self.size + off
        return self.pos

    def _block(self, i):
        b = self.cache.get(i)
        if b is None:
            lo, hi = i * self.BLOCK, min(self.size, (i + 1) * self.BLOCK) - 1
            for k in range(8):
                try:
                    req = urllib.request.Request(self.url, headers={**UA, "Range": f"bytes={lo}-{hi}"})
                    with urllib.request.urlopen(req, timeout=120) as r:
                        b = r.read()
                        check_range_response(r.status, r.headers.get("Content-Range"), b, lo, hi)
                    break
                except (OSError, urllib.error.URLError, HTTPException):  # IncompleteRead is not an OSError
                    if k == 7:
                        raise
                    time.sleep(3 * (k + 1))
            self.reqs += 1
            self.bytes += len(b)
            if len(self.cache) > 16:
                self.cache.pop(next(iter(self.cache)))
            self.cache[i] = b
        return b

    def read(self, n=-1):
        if n is None or n < 0:
            n = self.size - self.pos
        n = min(n, self.size - self.pos)
        out = []
        while n > 0:
            i, o = divmod(self.pos, self.BLOCK)
            b = self._block(i)[o : o + n]
            out.append(b)
            self.pos += len(b)
            n -= len(b)
        return b"".join(out)

    def readinto(self, buf):
        d = self.read(len(buf))
        buf[: len(d)] = d
        return len(d)


def read_metadata(path):
    """The case id of every row of the metadata file, in file order; also the number of rows whose `doc_id` is not the line number."""
    import numpy as np

    ids, bad = [], 0
    with open(path, "rb") as f:
        for i, line in enumerate(f):
            d = json.loads(line)
            ids.append(d["case_id"])
            bad += d["doc_id"] != i
    return np.array(ids, dtype=np.int64), bad


def read_cold(sources):
    """(case id, opinion id) pairs of the COLD parts, only those two columns. A source is a local parquet file path or a (url, size) pair."""
    import numpy as np
    import pyarrow as pa
    import pyarrow.compute as pc
    import pyarrow.parquet as pq

    cases, ops, nread = [], [], 0
    for s in sources:
        f = HttpRange(*s) if isinstance(s, tuple) else s
        pf = pq.ParquetFile(f)
        for g in range(pf.metadata.num_row_groups):
            tb = pf.read_row_group(g, columns=["id", "opinions.list.element.opinion_id"])
            lst = tb.column("opinions").combine_chunks()
            parent = pc.list_parent_indices(lst)
            flat = pc.list_flatten(lst).field("opinion_id")
            case = pc.take(tb.column("id").combine_chunks(), parent)
            cases.append(case.cast(pa.int64()).to_numpy())
            ops.append(flat.cast(pa.int64()).to_numpy())
        nread += 1
        if nread % 8 == 0:
            print(f"cold parts read: {nread} of {len(sources)}", flush=True)
    return np.concatenate(cases), np.concatenate(ops)


def citation_batches(path, block=64 << 20):
    """(citing opinion id, cited opinion id) arrays of the citation map, in blocks."""
    import pyarrow as pa
    import pyarrow.csv as pcsv

    need = ["cited_opinion_id", "citing_opinion_id"]
    conv = pcsv.ConvertOptions(include_columns=need, column_types={k: pa.int64() for k in need})
    rd = pcsv.open_csv(path, read_options=pcsv.ReadOptions(block_size=block), convert_options=conv)
    for batch in rd:
        yield batch.column("citing_opinion_id").to_numpy(), batch.column("cited_opinion_id").to_numpy()


def join(case, cold_case, cold_op, batches):
    """The join. `case`: case id of row i of the vector lane. Returns the sorted unique keys a * N + b (a cites b, a != b) and the counts."""
    import numpy as np

    n = len(case)
    order = np.argsort(case, kind="stable")
    cs = case[order]
    dup_case = int((cs[1:] == cs[:-1]).sum())
    pos = np.searchsorted(cs, cold_case)
    pos[pos >= n] = n - 1
    inset = cs[pos] == cold_case
    row_of_pair = order[pos[inset]]
    op_ids = cold_op[inset]
    o2 = np.argsort(op_ids, kind="stable")
    op_sorted, op_row = op_ids[o2], row_of_pair[o2]
    dup_op = int((op_sorted[1:] == op_sorted[:-1]).sum())
    rows_with_op = np.zeros(n, dtype=bool)
    rows_with_op[row_of_pair] = True
    tot = both = loops = 0
    keys = []
    N = np.int64(n)
    for a, b in batches:
        tot += len(a)
        pa_, pb_ = np.searchsorted(op_sorted, a), np.searchsorted(op_sorted, b)
        pa_[pa_ >= len(op_sorted)] = len(op_sorted) - 1
        pb_[pb_ >= len(op_sorted)] = len(op_sorted) - 1
        m = (op_sorted[pa_] == a) & (op_sorted[pb_] == b)
        both += int(m.sum())
        ra, rb = op_row[pa_[m]], op_row[pb_[m]]
        sl = ra == rb
        loops += int(sl.sum())
        keys.append(np.unique(ra[~sl].astype(np.int64) * N + rb[~sl]))
        if len(keys) >= 16:
            keys = [np.unique(np.concatenate(keys))]
    k = np.unique(np.concatenate(keys)) if keys else np.empty(0, dtype=np.int64)
    counts = {
        "caselaw_rows": n,
        "duplicate_case_ids": dup_case,
        "cold_opinion_rows": int(len(cold_case)),
        "cold_opinion_rows_in_caselaw_set": int(inset.sum()),
        "caselaw_rows_with_opinion_id": int(rows_with_op.sum()),
        "opinion_ids_shared_by_two_cases": dup_op,
        "citation_map_edges": tot,
        "edges_with_both_ends_in_caselaw_set": both,
        "self_loop_case_edges": loops,
        "case_to_case_unique_edges": int(len(k)),
    }
    return k, counts


def prefix_edges(keys, n, prefix):
    """The edges (citing row, cited row) with both ends below `prefix`, in the order of `keys`."""
    a, b = keys // n, keys % n
    m = (a < prefix) & (b < prefix)
    return a[m], b[m]


def prefix_stats(a, b, prefix):
    import numpy as np

    out_d, in_d = np.bincount(a, minlength=prefix)[:prefix], np.bincount(b, minlength=prefix)[:prefix]
    deg = out_d + in_d
    return {
        "edges": int(len(a)),
        "share_nodes_with_an_edge": round(float((deg > 0).mean()), 6),
        "share_nodes_with_out_edge": round(float((out_d > 0).mean()), 6),
        "median_out_degree_of_nodes_with_out_edge": float(np.median(out_d[out_d > 0])) if (out_d > 0).any() else None,
    }


def write_edges(path, a, b):
    """Little-endian uint32 pairs; returns (bytes, sha256)."""
    import numpy as np

    arr = np.empty((len(a), 2), dtype="<u4")
    arr[:, 0], arr[:, 1] = a, b
    data = arr.tobytes()
    with open(path, "wb") as f:
        f.write(data)
    return len(data), hashlib.sha256(data).hexdigest()


def build(case, cold_case, cold_op, batches, out):
    keys, counts = join(case, cold_case, cold_op, batches)
    n = len(case)
    res = {"counts": counts, "prefixes": {}, "files": {}}
    os.makedirs(out, exist_ok=True)
    for p in sorted({min(x, n) for x in PREFIXES} | {n}):
        a, b = prefix_edges(keys, n, p)
        name = f"edges_{p}.u32"
        size, sha = write_edges(os.path.join(out, name), a, b)
        res["prefixes"][str(p)] = prefix_stats(a, b, p)
        res["files"][name] = {"bytes": size, "sha256": sha, "rows": int(len(a))}
    return res


def manifest_entry():
    with open(MANIFEST, encoding="utf-8") as f:
        return [d for d in json.load(f)["datasets"] if d["id"] == ID][0]


def compare(res, entry):
    bad = []
    want = {f["path"].split("/")[-1]: f for f in entry["files"]}
    for name in sorted(set(want) | set(res["files"])):
        if name not in want or name not in res["files"]:
            bad.append(f"{name}: built {name in res['files']}, pinned {name in want}")
            continue
        for k in ("bytes", "sha256", "rows"):
            if res["files"][name][k] != want[name][k]:
                bad.append(f"{name}: {k} {res['files'][name][k]}, the pin says {want[name][k]}")
    for k, v in entry.get("counts", {}).items():
        if res["counts"].get(k) != v:
            bad.append(f"counts.{k}: {res['counts'].get(k)}, the pin says {v}")
    return bad


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--metadata", required=True, help="caselaw_base_metadata.jsonl")
    ap.add_argument("--citations", required=True, help="citation-map-2026-09-30.csv.bz2")
    ap.add_argument(
        "--cold-dir",
        help="local parquet parts of COLD Cases (a test); without it the parts of the manifest are read by range request",
    )
    ap.add_argument("--out", required=True)
    ap.add_argument(
        "--check", action="store_true", help="compare the result with the manifest entry and fail on any difference"
    )
    ap.add_argument(
        "--rows", type=int, default=None, help="rows the metadata must have (default: from the manifest, 7,414,023)"
    )
    a = ap.parse_args(argv)
    t0 = time.time()
    case, bad_doc = read_metadata(a.metadata)
    print(
        f"metadata: {len(case)} rows, doc_id differs from the line number in {bad_doc}, {time.time() - t0:.0f} s",
        flush=True,
    )
    if a.cold_dir:
        srcs = sorted(os.path.join(a.cold_dir, p) for p in os.listdir(a.cold_dir) if p.endswith(".parquet"))
    else:
        srcs = [
            (f["url"], f["bytes"])
            for f in [d for d in json.load(open(MANIFEST, encoding="utf-8"))["datasets"] if d["id"] == "cold-cases"][0][
                "files"
            ]
        ]
    cold_case, cold_op = read_cold(srcs)
    print(f"COLD: {len(cold_case)} opinion rows of {len(srcs)} parts, {time.time() - t0:.0f} s", flush=True)
    res = build(case, cold_case, cold_op, citation_batches(a.citations), a.out)
    res["counts"]["doc_id_not_line_number"] = bad_doc
    res["counts"]["seconds"] = round(time.time() - t0)
    res["vector_prefix_ranges"] = {
        str(p): {"base_1536": vector_prefix_range(p, 1536)[0], "bytes": vector_prefix_range(p, 1536)[1]}
        for p in PREFIXES
    }
    with open(os.path.join(a.out, "join.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1)
    print(json.dumps(res, indent=1), flush=True)
    if not a.check:
        return 0
    bad = compare(res, manifest_entry())
    for b in bad:
        print("FAIL " + b)
        if os.environ.get("GITHUB_ACTIONS"):
            print("::error::" + b)
    print("OK: the built files and counts equal the manifest" if not bad else f"FAIL: {len(bad)}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
