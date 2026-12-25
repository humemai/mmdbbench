"""Measure the published OpenAlex works (Hugging Face dataset humemai/mmdbbench-openalex) the way the document lanes use them (humemai/mmdbbench#337).

The files are read as downloaded: nothing here knows how they were sampled. Two checks, both on the published bytes:

    uv run --no-project python -I experiments/tools/check_openalex_published.py stats --root DIR [--size small|large|both] [--workers N]
        for each size: the works and the JSON bytes (the line plus its newline, before compression), bytes per work (mean, median, 99th percentile,
        smallest, largest), the number of values per binding family that reach 20 works (D08 (type, year), D10 (oa_status, year), D11 topic, D13 DOI
        registrant) and the number of (type, year) pairs that have a D07a cut matching 10 to 30 works. The works and bytes must equal the pin
        in datasets/hf-openalex.json (`json_bytes`, `works`), the SHA-256 of every file must equal SHA256SUMS, and SHA256SUMS must equal its pinned hash.
    uv run --no-project python -I experiments/tools/check_openalex_published.py draw --root DIR --size small|large
        runs the harness's own draw (`experiments/document_lanes/document_data.py` draw_params, profile small, seed 20261203) on the published files,
        which counts the works every drawn binding matches and stops when a read binding matches fewer than 20 works or a D07a predicate falls outside
        10 to 30. The match counts are printed per family. The insert set of the harness is not published as such (it is the next ranks of the pool),
        so the loaded files stand in for it: it only decides the absent keys of D06 (which then exist, so D06 is not examined), never a binding.

DIR holds `small/`, `large/`, `ids/` and `SHA256SUMS` as downloaded (`huggingface.co/datasets/humemai/mmdbbench-openalex`). Standard library only.
Exit status 0 when every check passed, 1 when one failed.
"""

import argparse
import bisect
import collections
import concurrent.futures as cf
import gzip
import hashlib
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
PIN = os.path.join(REPO, "datasets", "hf-openalex.json")
sys.path.insert(0, os.path.join(REPO, "experiments", "document_lanes"))
import document_data as dd  # noqa: E402

FLOOR = dd.PROFILES["small"]["floor"]
D07A_LO, D07A_HI = dd.PROFILES["small"]["d07a"]
FAILURES = []


def fail(msg):
    FAILURES.append(msg)
    print("FAIL " + msg, flush=True)
    if os.environ.get("GITHUB_ACTIONS"):
        print("::error::" + msg)


def files_of(root, size):
    d = os.path.join(root, size)
    return sorted(os.path.join(d, f) for f in os.listdir(d) if f.endswith(".jsonl.gz"))


def read_sums(root):
    sums = {}
    with open(os.path.join(root, "SHA256SUMS"), encoding="utf-8") as f:
        for line in f:
            h, _, p = line.rstrip("\n").partition("  ")
            sums[p] = h
    return sums


def check_listed_extras(root, sums):
    """Every file SHA256SUMS lists outside the two work folders (the `ids/` files) must exist and match its entry: the work scan reads only `small/` and `large/`,
    so without this a missing or changed ID file would not change the result (humemai/mmdbbench#766). Returns the number of files checked."""
    n = 0
    for rel in sorted(sums):
        if rel.split("/", 1)[0] in ("small", "large"):
            continue
        path = os.path.join(root, rel)
        if not os.path.isfile(path):
            fail(f"{rel}: listed in SHA256SUMS, not found under {root}")
            continue
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for blk in iter(lambda: f.read(1 << 20), b""):
                h.update(blk)
        if h.hexdigest() != sums[rel]:
            fail(f"{rel}: SHA-256 {h.hexdigest()} is not the one in SHA256SUMS ({sums[rel]})")
        n += 1
    return n


def scan_file(path):
    """One file: its SHA-256, the works, the byte length of every line, and the counters of the binding families."""
    raw = open(path, "rb").read()
    sha = hashlib.sha256(raw).hexdigest()
    import io

    lens = []
    type_year, status_year, topics, doi = (
        collections.Counter(),
        collections.Counter(),
        collections.Counter(),
        collections.Counter(),
    )
    cbc_by_ty = {}
    with gzip.open(io.BytesIO(raw), "rb") as g:
        for ln in g:
            lens.append(len(ln) if ln.endswith(b"\n") else len(ln) + 1)
            d = json.loads(ln)
            t, y, c = d.get("type"), d.get("publication_year"), d.get("cited_by_count")
            if t is not None and y is not None:
                type_year[(t, y)] += 1
                if isinstance(c, int):
                    cbc_by_ty.setdefault((t, y), collections.Counter())[c] += 1
            s = dd.g(d, "open_access", "oa_status")
            if s is not None and y is not None:
                status_year[(s, y)] += 1
            for tid in {tp["id"] for tp in d.get("topics") or [] if isinstance(tp, dict) and tp.get("id")}:
                topics[tid] += 1
            r = dd.doi_registrant(d)
            if r:
                doi[r] += 1
    return {
        "path": path,
        "sha256": sha,
        "lens": lens,
        "type_year": type_year,
        "status_year": status_year,
        "topics": topics,
        "doi": doi,
        "cbc": cbc_by_ty,
    }


def d07a_ok(counter):
    """The harness's rule: a cut value c exists whose count of works with cited_by_count >= c lies in 10 to 30 (c taken among the first 30 works)."""
    vs = sorted(counter.elements(), reverse=True)
    asc = vs[::-1]
    for m in range(min(len(vs), D07A_HI), 0, -1):
        c = vs[m - 1]
        cnt = len(asc) - bisect.bisect_left(asc, c)
        if D07A_LO <= cnt <= D07A_HI:
            return True
    return False


def pct(sorted_lens, q):
    return sorted_lens[min(len(sorted_lens) - 1, int(q * len(sorted_lens)))]


def cmd_stats(a):
    pin = json.load(open(PIN, encoding="utf-8"))
    sums = read_sums(a.root)
    with open(os.path.join(a.root, "SHA256SUMS"), "rb") as f:
        got = hashlib.sha256(f.read()).hexdigest()
    if got != pin["sha256sums_sha256"]:
        fail(f"SHA256SUMS hash {got} is not the pinned {pin['sha256sums_sha256']}")
    sizes = ["small", "large"] if a.size == "both" else [a.size]
    print(f"listed files outside small/ and large/ checked: {check_listed_extras(a.root, sums)}", flush=True)
    out = {}
    for size in sizes:
        t0 = time.time()
        files = files_of(a.root, size)
        if len(files) != pin["folders"][size]["files"]:
            fail(f"{size}: {len(files)} files, pinned {pin['folders'][size]['files']}")
        lens, ty, sy, tp, dr, cbc = (
            [],
            collections.Counter(),
            collections.Counter(),
            collections.Counter(),
            collections.Counter(),
            {},
        )
        with cf.ProcessPoolExecutor(a.workers) as ex:
            for r in ex.map(scan_file, files, chunksize=4):
                rel = os.path.relpath(r["path"], a.root)
                if sums.get(rel) != r["sha256"]:
                    fail(f"{rel}: SHA-256 {r['sha256']} is not the one in SHA256SUMS ({sums.get(rel)})")
                lens.extend(r["lens"])
                ty.update(r["type_year"])
                sy.update(r["status_year"])
                tp.update(r["topics"])
                dr.update(r["doi"])
                for k, v in r["cbc"].items():
                    cbc.setdefault(k, collections.Counter()).update(v)
        lens.sort()
        works, total = len(lens), sum(lens)
        want_w, want_b = pin["works"][size], pin["json_bytes"][size]
        if (works, total) != (want_w, want_b):
            fail(f"{size}: {works} works and {total} JSON bytes, pinned {want_w} and {want_b}")
        d07 = sum(1 for k in sorted(cbc) if d07a_ok(cbc[k]))
        res = {
            "works": works,
            "json_bytes": total,
            "bytes_per_work_mean": round(total / works, 1),
            "median": pct(lens, 0.5),
            "p99": pct(lens, 0.99),
            "smallest": lens[0],
            "largest": lens[-1],
            "values_with_at_least_20_works": {
                "D08 (type, year)": sum(1 for c in ty.values() if c >= FLOOR),
                "D10 (oa_status, year)": sum(1 for c in sy.values() if c >= FLOOR),
                "D11 topic": sum(1 for c in tp.values() if c >= FLOOR),
                "D13 DOI registrant": sum(1 for c in dr.values() if c >= FLOOR),
            },
            "values_in_all": {
                "D08 (type, year)": len(ty),
                "D10 (oa_status, year)": len(sy),
                "D11 topic": len(tp),
                "D13 DOI registrant": len(dr),
            },
            "d07a_type_year_pairs_with_a_10_to_30_cut": d07,
            "seconds": round(time.time() - t0),
        }
        need = 2 * (
            dd.PROFILES["small"]["d07a_ops"] + dd.warm_of(dd.PROFILES["small"]["d07a_ops"])
        )  # D07a and D20 share none
        for fam, n in res["values_with_at_least_20_works"].items():
            if n < dd.PROFILES["small"]["K"]:
                fail(f"{size}: {fam}: {n} values reach {FLOOR} works, {dd.PROFILES['small']['K']} are drawn")
        if d07 < need:
            fail(f"{size}: D07a and D20: {d07} (type, year) pairs have a cut, {need} predicates are drawn")
        out[size] = res
        print(f"{size}: " + json.dumps(res), flush=True)
    summary(out, "stats")
    return finish(out)


def cmd_draw(a):
    load = files_of(a.root, a.size)
    ins = load  # only the keys of D06 that must not exist come from it; no binding depends on it
    t0 = time.time()
    params, _ = dd.draw_params(
        load, ins, "small"
    )  # raises SystemExit when a binding is outside its rule (check_floors)
    counts = params["match_counts"]
    res = {
        "size": a.size,
        "works": params["works"],
        "seed": params["seed"],
        "floor": params["floor"],
        "d07a_range": params["d07a_range"],
        "seconds": round(time.time() - t0),
        "match_counts": {q: {"bindings": len(ns), "min": min(ns), "max": max(ns)} for q, ns in counts.items()},
    }
    for q, ns in counts.items():
        lo, hi = params["d07a_range"] if q in ("D07a", "D20") else (params["floor"], None)
        if min(ns) < lo or (hi is not None and max(ns) > hi):
            fail(f"{a.size}: {q} has a binding outside its rule: {ns}")
    print(json.dumps(res), flush=True)
    summary({a.size: res}, "draw")
    return finish(res)


def summary(res, what):
    p = os.environ.get("GITHUB_STEP_SUMMARY")
    if p:
        with open(p, "a", encoding="utf-8") as f:
            f.write(f"### OpenAlex published files: {what}\n\n```json\n{json.dumps(res, indent=1)}\n```\n")


def finish(res):
    print("FAIL: %d" % len(FAILURES) if FAILURES else "OK", flush=True)
    return 1 if FAILURES else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("stats")
    s.add_argument("--root", required=True)
    s.add_argument("--size", choices=["small", "large", "both"], default="both")
    s.add_argument("--workers", type=int, default=os.cpu_count() or 2)
    d = sub.add_parser("draw")
    d.add_argument("--root", required=True)
    d.add_argument("--size", choices=["small", "large"], required=True)
    a = ap.parse_args()
    try:
        return {"stats": cmd_stats, "draw": cmd_draw}[a.cmd](a)
    except SystemExit as e:
        if isinstance(e.code, str):
            fail(e.code)
            return 1
        raise


if __name__ == "__main__":
    sys.exit(main())
