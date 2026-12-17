"""Count the rows of the LDBC SNB archives of `datasets/manifest.json` and compare them with the pinned counts (humemai/mmdbbench#340).

The scale-factor name does not identify one data set, so the manifest pins files by name and checksum; this counts what is inside them. Four kinds of archive:

- Interactive v1 `social_network-sfN-CsvCompositeMergeForeign-LongDateFormatter`: vertices (the rows of the eight node files), edges (the rows of the ten edge
  files plus every non-empty foreign key column that the merged form keeps inside a node file: person place, forum moderator, post creator, forum and place,
  comment creator, place and reply-of, tag type, tag class parent, place parent, organisation place), and the operations of the update stream by type.
- `interactive-updates-sfN` (parquet): rows per entity of the inserts and of the deletes, read from the parquet footers.
- `social-network-sfN-{merged,projected}-fk` of LSQB: rows per node and edge table.
- BI `bi-sfN-composite-{merged,projected}-fk`: rows per phase (initial snapshot, inserts, deletes), kind and entity, summed over the batches; one header per part file.
The counts of SF1 reproduce the numbers of the design (3,181,724 vertices and 17,256,038 edges of the Interactive set).

    uv run --no-project --with pyarrow python -I experiments/tools/check_snb_counts.py --sf 10 --dir DIR            # compare with the manifest
    uv run --no-project --with pyarrow python -I experiments/tools/check_snb_counts.py --sf 10 --dir DIR --print    # print the counts as JSON (to pin them)

DIR holds the archives under the file names of the manifest (the base name of each `path`). Streaming: nothing is unpacked except one parquet file at a time.
"""

import argparse
import gzip
import json
import os
import re
import subprocess
import sys
import tarfile
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
MANIFEST = os.path.join(REPO, "datasets", "manifest.json")
CHUNK = 1 << 22

NODE_FILES = ["person", "forum", "post", "comment", "tag", "tagclass", "place", "organisation"]
# the foreign key columns that sit inside a node file of the merged form: file -> columns counted from the right of the line (the text of a post or a comment may
# hold any character, so these are read from the end, where the columns have a fixed place), or from the left for the files with no free text before them
FK_RIGHT = {"post": 3, "comment": 4, "forum": 1, "tag": 1, "tagclass": 1, "place": 1, "organisation": 1}
FK_LEFT = {
    "person": 8
}  # `place` is the ninth column of person_0_0.csv (id|firstName|lastName|gender|birthday|creationDate|locationIP|browserUsed|place|...)
EDGE_FILE = re.compile(r"^[a-z]+_[a-zA-Z]+_[a-z]+_0_0\.csv$")


def stream(path):
    """The members of a .tar.zst as (name, size, file object) in one pass; the file object is valid until the next member."""
    with open(path, "rb") as src:  # on stdin, so that a link to the archive reads too
        p = subprocess.Popen(["zstd", "-dc"], stdin=src, stdout=subprocess.PIPE)
        with tarfile.open(fileobj=p.stdout, mode="r|") as t:
            for m in t:
                if m.isfile():
                    yield m.name, m.size, t.extractfile(m)
        code = p.wait()
    if code != 0:
        raise RuntimeError(f"zstd could not read {path}")


def lines_of(f):
    n, last = 0, b"\n"
    while True:
        b = f.read(CHUNK)
        if not b:
            return n + (last != b"\n")
        n += b.count(b"\n")
        last = b[-1:]


def count_interactive(path):
    vertices, edge_files, fk, ops = {}, {}, {}, {}
    for name, _, f in stream(path):
        base = name.rsplit("/", 1)[-1]
        if base.startswith("."):
            continue
        stem = base[: -len("_0_0.csv")] if base.endswith("_0_0.csv") else None
        if stem in NODE_FILES:
            header = f.readline().rstrip(b"\n").split(b"|")
            n, nonempty = 0, 0
            right, left = FK_RIGHT.get(stem, 0), FK_LEFT.get(stem)
            for line in f:
                n += 1
                cols = line.rstrip(b"\n").split(b"|")
                if left is not None:
                    nonempty += cols[left] != b""
                else:
                    nonempty += sum(c != b"" for c in cols[-right:])
            if left is not None and header[left] != b"place":
                raise RuntimeError(f"{name}: column {left} is {header[left]!r}, expected place")
            vertices[stem] = n
            fk[stem] = nonempty
        elif EDGE_FILE.match(base) and "/dynamic/" in name:
            edge_files[base[: -len("_0_0.csv")]] = lines_of(f) - 1
        elif base.startswith("updateStream_") and base.endswith(".csv"):
            for line in f:
                t = line.split(b"|", 3)[2].decode()
                ops[t] = ops.get(t, 0) + 1
    return {
        "vertices": vertices,
        "edge_files": edge_files,
        "foreign_key_edges": fk,
        "update_stream_operations": dict(sorted(ops.items(), key=lambda kv: int(kv[0]))),
        "total_vertices": sum(vertices.values()),
        "total_edges": sum(edge_files.values()) + sum(fk.values()),
    }


def count_updates(path):
    import pyarrow.parquet as pq

    out = {}
    with tempfile.TemporaryDirectory() as tmp:
        for name, _, f in stream(path):
            if not name.endswith(".parquet"):
                continue
            key = "/".join(name.split("/")[-2:])[: -len(".parquet")]
            tmpf = os.path.join(tmp, "x.parquet")
            with open(tmpf, "wb") as o:
                while True:
                    b = f.read(CHUNK)
                    if not b:
                        break
                    o.write(b)
            out[key] = out.get(key, 0) + pq.ParquetFile(tmpf).metadata.num_rows
            os.remove(tmpf)
    return {"rows": dict(sorted(out.items())), "total_rows": sum(out.values())}


def count_bi(path):
    out, files = {}, {}
    for name, _, f in stream(path):
        if not name.endswith(".csv.gz"):
            continue
        rel = re.sub(r"^.*?/composite-[a-z]+-fk/", "", name)
        parts = rel.split("/")
        key = "/".join(parts[:3])  # phase/kind/entity, the batch folders and part files are summed
        with gzip.GzipFile(fileobj=f) as g:
            n = lines_of(g) - 1
        out[key] = out.get(key, 0) + n
        files[key] = files.get(key, 0) + 1
    return {
        "rows": dict(sorted(out.items())),
        "part_files": dict(sorted(files.items())),
        "total_rows": sum(out.values()),
    }


def count_lsqb(path):
    """The LSQB archives: one csv per table with one header line; a node table has no `_` in its name. The DuckDB load of LSQB counts other numbers (`check_lsqb.py`): it
    loads 10 of the 14 merged-fk edge tables (the four with one row to a few rows are columns of a node table there) and inserts every `knows` edge a second time, in reverse."""
    nodes, edges = {}, {}
    for name, _, f in stream(path):
        base = name.rsplit("/", 1)[-1]
        if base.endswith(".csv"):
            (edges if "_" in base else nodes)[base[:-4]] = lines_of(f) - 1
    return {
        "node_tables": dict(sorted(nodes.items())),
        "edge_tables": dict(sorted(edges.items())),
        "total_nodes": sum(nodes.values()),
        "total_edges": sum(edges.values()),
    }


def counter_of(path):
    base = os.path.basename(path)
    if base.startswith("social-network-sf") and base.endswith(("-merged-fk.tar.zst", "-projected-fk.tar.zst")):
        return count_lsqb
    if base.startswith("social_network-"):
        return count_interactive
    if base.startswith("interactive-updates-"):
        return count_updates
    if base.startswith("bi-") and "-composite-" in base and "md5sums" not in base:
        return count_bi
    return None


def diff(prefix, want, got, bad):
    if isinstance(want, dict) and isinstance(got, dict):
        for k in sorted(set(want) | set(got)):
            if k not in want:
                bad.append(f"{prefix}/{k}: counted {got[k]}, not in the pin")
            elif k not in got:
                bad.append(f"{prefix}/{k}: pinned {want[k]}, not found")
            else:
                diff(f"{prefix}/{k}", want[k], got[k], bad)
    elif want != got:
        bad.append(f"{prefix}: counted {got}, the pin says {want}")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--sf", required=True)
    ap.add_argument("--dir", required=True)
    ap.add_argument("--print", action="store_true", help="print the counts as JSON, compare nothing")
    ap.add_argument("--only", default="", help="a substring of the archive name: count only those")
    ap.add_argument(
        "--save",
        help="also write the counts of every archive to this JSON file (to pin them, or to keep them as a record of the run)",
    )
    a = ap.parse_args(argv)
    with open(MANIFEST, encoding="utf-8") as f:
        sets = [d for d in json.load(f)["datasets"] if d["id"] in (f"ldbc-snb-sf{a.sf}", f"lsqb-sf{a.sf}")]
    bad, printed = [], {}
    for e in [e for d in sets for e in d["files"]]:
        base = os.path.basename(e["path"])
        fn = counter_of(base)
        if fn is None or a.only not in base:
            continue
        got = fn(os.path.join(a.dir, base))
        print(f"{base}: " + json.dumps({k: v for k, v in got.items() if k.startswith("total")}), flush=True)
        printed[e["path"]] = got
        if not a.print:
            if "counts" not in e:
                bad.append(f"{e['path']}: no counts in the manifest")
            else:
                diff(e["path"], e["counts"], got, bad)
    if not printed:  # nothing matched (a typo in --only, or an SF with no archive): never report success for a check that compared nothing (#764)
        msg = f"no archive matched (--sf {a.sf}, --only {a.only!r}); nothing was counted or compared"
        print("FAIL: " + msg)
        if os.environ.get("GITHUB_ACTIONS"):
            print("::error::" + msg)
        return 1
    if a.save:
        with open(a.save, "w", encoding="utf-8") as f:
            json.dump(printed, f, indent=1)
    if a.print:
        print(json.dumps(printed, indent=1))
        return 0
    for b in bad:
        print("FAIL " + b)
        if os.environ.get("GITHUB_ACTIONS"):
            print("::error::" + b)
    print("OK: every count equals the manifest" if not bad else f"FAIL: {len(bad)}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
