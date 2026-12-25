"""Data of the document lanes: OpenAlex works as gzip JSON lines, the seeded parameters, the oracle, and the answer comparison (stdlib only).

Layout of a data root (the `inputs.json` manifest lists every file with its bytes and SHA-256, `check-data` verifies them):

    load/*.jsonl.gz     the works that are loaded into every engine (the small size, as published by the sampling kit, records byte for byte)
    insert/*.jsonl.gz   works that are NOT in the loaded set (the next ranks of the same seeded pool), the source of D02, D03 and D06 inserts

The oracle is plain Python over the same files, so an engine's answer is never compared with another engine's answer.
"""

import bisect
import collections
import gzip
import hashlib
import json
import math
import os
import random

SEED = 20261203
OA_STATUS = ["gold", "green", "hybrid", "bronze", "closed", "diamond"]

# Sizes of the timed cells. `small` is the size of the registration; `smoke` is the smoke and the tests, and its rows are never data of a study.
# `floor` is the fewest works a read binding of D08 to D11 and D13 may match, and `d07a` the range of works one D07a predicate may match (design 3.3).
# A smoke profile scales both to its small pool; the rule is the same and `draw_params` stops when a drawn binding breaks it.
PROFILES = {
    "small": {"K": 5, "ops": 1000, "batch": 1000, "batches": 10, "d07a_ops": 20, "floor": 20, "d07a": (10, 30)},
    "smoke": {"K": 3, "ops": 20, "batch": 8, "batches": 3, "d07a_ops": 3, "floor": 5, "d07a": (3, 30)},
    "micro": {
        "K": 1,
        "ops": 1,
        "batch": 1,
        "batches": 1,
        "d07a_ops": 1,
        "floor": 1,
        "d07a": (1, 30),
    },  # the kit's 6-work smoke pool: smoke only
}
WARM_SHARE = 0.10
LIMITS = {"D08": 20, "D09": 100, "D10": 100, "D11": 100, "D13": 100, "D15": 100}
REL_TOL = 1e-9
TOP_TOPICS = 20  # D14


def warm_of(n):
    return max(1, int(n * WARM_SHARE))


def sizes(profile):
    """Counts the profile asks of the data: keys per write cell (warm + timed) and the insert works that must exist."""
    p = PROFILES[profile]
    keys = p["ops"] + warm_of(p["ops"])
    batch_total = (p["batches"] + warm_of(p["batches"])) * p["batch"]
    first = max(
        keys, batch_total
    )  # the insert works of D02 and D03 are the first of the set; D06's absent keys are the next ones, never the same
    return {
        "keys": keys,
        "inserts": first,
        "absent": keys // 2 + 1,
        "insert_set": first + keys // 2 + 1,
        "d07a": p["d07a_ops"] + warm_of(p["d07a_ops"]),
    }


# ---------------------------------------------------------------- files


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def files_of(root, part):
    d = os.path.join(root, part)
    return sorted(os.path.join(d, f) for f in os.listdir(d) if f.endswith(".jsonl.gz")) if os.path.isdir(d) else []


def iter_lines(paths):
    for p in paths:
        with gzip.open(p, "rb") as g:
            for ln in g:
                ln = ln.rstrip(b"\n")
                if ln:
                    yield ln


def iter_docs(paths):
    """(id, parsed record, raw line) for every work, in file order."""
    for ln in iter_lines(paths):
        d = json.loads(ln)
        yield d["id"], d, ln


def write_manifest(root, **facts):
    files = {}
    for part in ("load", "insert"):
        for p in files_of(root, part):
            rel = os.path.relpath(p, root)
            files[rel] = {"bytes": os.path.getsize(p), "sha256": sha256_file(p)}
    man = {"dataset": "openalex-works", "files": files, **facts}
    with open(os.path.join(root, "inputs.json"), "w") as fh:
        json.dump(man, fh, indent=1, sort_keys=True)
    return man


# ---------------------------------------------------------------- comparison (design 3.3, "How answers are compared")


def norm(x):
    """Absent equals null: a key with a null value is dropped, recursively (arrays keep their elements and their order)."""
    if isinstance(x, dict):
        return {k: norm(v) for k, v in x.items() if v is not None and not str(k).startswith("@")}
    if isinstance(x, (list, tuple)):
        return [norm(v) for v in x]
    return x


def same(a, b):
    """Objects as unordered key sets, arrays in order, integers exactly, an integer and a float of one value equal, floats within 1e-9 relative."""
    if isinstance(a, dict) and isinstance(b, dict):
        return set(a) == set(b) and all(same(a[k], b[k]) for k in a)
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if isinstance(a, int) and isinstance(b, int):
            return a == b
        return a == b or abs(a - b) <= REL_TOL * max(abs(a), abs(b))
    return a == b


def equal(got, want):
    return same(norm(got), norm(want))


def ids_checksum(ids):
    return hashlib.sha256("\n".join(sorted(ids)).encode("utf-8")).hexdigest()[:16]


# ---------------------------------------------------------------- the oracle's own reading of a work


def g(d, *path):
    for k in path:
        d = d.get(k) if isinstance(d, dict) else None
        if d is None:
            return None
    return d


def doi_registrant(d):
    """`https://doi.org/10.1016/` of a work's DOI (inside `ids`), the anchored prefix of D13, or None."""
    doi = g(d, "ids", "doi")
    if not isinstance(doi, str):
        return None
    parts = doi.split("/")
    return "/".join(parts[:4]) + "/" if len(parts) >= 5 else None


class TopN:
    """The n smallest keys, kept sorted (bisect), so a pass over 1M works holds 100 entries per binding."""

    def __init__(self, n):
        self.n, self.a = n, []

    def add(self, key):
        if len(self.a) < self.n or key < self.a[-1]:
            bisect.insort(self.a, key)
            del self.a[self.n :]


def apply_op(cell, op, doc):
    """The oracle's state of a work after one write: what a read of the whole document must return (None: the work is gone)."""
    d = json.loads(json.dumps(doc))
    if cell == "D20":
        d.setdefault("open_access", {})["oa_status"] = op["status"]
    elif cell == "D04a":
        d.setdefault("open_access", {})["oa_status"] = op["status"]
        d["cited_by_count"] = op["cited_by_count"]
    elif cell == "D04b":
        d["authorships"][op["i"]]["is_corresponding"] = op["value"]
    elif cell == "D05":
        d["keywords"].append(op["keyword"])
        d["cited_by_count"] = (d.get("cited_by_count") or 0) + 1
    elif cell == "D06":
        d["cited_by_count"], d["type"] = op["cited_by_count"], op["type"]
    elif cell == "D07b":
        return None
    return d


def new_work_for_d06(op):
    """The work an upsert creates when the key is absent: the key and the two listed fields, nothing else (a question of the PR, design 3.3)."""
    return {"id": op["key"], "cited_by_count": op["cited_by_count"], "type": op["type"]}


# ---------------------------------------------------------------- parameters and expected answers


def _pick(rng, items, k):
    items = sorted(items)
    if not items:
        return []
    return [items[rng.randrange(len(items))] for _ in range(k)] if len(items) < k else rng.sample(items, k)


def _reservoir(rng, k, ok):
    """Seeded reservoir of k (doc) with `ok(doc)`. Returns an object with add(id, doc) and items()."""

    class R:
        def __init__(self):
            self.h = []

        def add(self, i, d):
            if not ok(d):
                return
            r = rng.random()
            if len(self.h) < k:
                self.h.append((r, i, d))
                self.h.sort(key=lambda t: t[0])
            elif r < self.h[-1][0]:
                self.h[-1] = (r, i, d)
                self.h.sort(key=lambda t: t[0])

        def items(self):
            return [(i, d) for _, i, d in self.h]

    return R()


def draw_params(load_files, insert_files, profile, seed=SEED, log=print):
    """Two streaming passes over the loaded works. Returns (params, golden) where `golden` is {id: original record} of every key a cell touches.

    Pass 1 draws the keys (seeded reservoirs, one per write cell and one for D01) and the observed value sets; the bindings are then drawn from those
    by one seeded generator per query, so the same files and seed give the same parameters. Pass 2 computes the expected answer of every read binding.
    """
    p, n = PROFILES[profile], sizes(profile)
    rngs = {q: random.Random(f"{seed}/{q}") for q in ("D01", "D04a", "D04b", "D05", "D06", "D07b", "D21", "bind")}
    res = {
        "D01": _reservoir(rngs["D01"], n["keys"], lambda d: True),
        "D04a": _reservoir(rngs["D04a"], n["keys"], lambda d: True),
        "D04b": _reservoir(rngs["D04b"], n["keys"], lambda d: bool(d.get("authorships"))),
        "D05": _reservoir(
            rngs["D05"], n["keys"], lambda d: isinstance(d.get("keywords"), list) and len(d["keywords"]) > 0
        ),
        "D06": _reservoir(rngs["D06"], n["keys"], lambda d: True),
        "D07b": _reservoir(rngs["D07b"], n["keys"], lambda d: True),
        "D21": _reservoir(rngs["D21"], n["keys"], lambda d: True),
    }
    floor, (d07a_lo, d07a_hi) = p["floor"], p["d07a"]
    type_year, status_year, topics, doi, cbc = {}, {}, {}, {}, {}
    cbc_by_ty = {}
    total, ids, years, date_years = 0, set(), {}, collections.Counter()
    authors = (collections.Counter(), collections.Counter())  # D15: works per country, same element and any two
    ids_same, extra = {}, {}  # D15: the first ids of each country, and the smallest id only a two-element match finds
    for i, d, _ in iter_docs(load_files):
        total += 1
        only_cross = collections.Counter(), collections.Counter()
        corresponding_in(d, only_cross)
        for c in only_cross[0]:
            ids_same.setdefault(c, TopN(LIMITS["D15"])).add(i)
        for c in only_cross[1]:
            if c not in only_cross[0]:
                extra[c] = min(i, extra.get(c, i))
        ids.add(i)
        corresponding_in(d, authors)
        if d.get("publication_date"):
            date_years[int(d["publication_date"][:4])] += 1
        if d.get("publication_year") is not None:
            years[d["publication_year"]] = years.get(d["publication_year"], 0) + 1
        for r in res.values():
            r.add(i, d)
        t, y, c = d.get("type"), d.get("publication_year"), d.get("cited_by_count")
        if t is not None and y is not None:
            type_year[(t, y)] = type_year.get((t, y), 0) + 1
            if isinstance(c, int):
                cbc_by_ty.setdefault((t, y), []).append(c)
        s = g(d, "open_access", "oa_status")
        if s is not None and y is not None:
            status_year[(s, y)] = status_year.get((s, y), 0) + 1
        for tid in {
            tp["id"] for tp in d.get("topics") or [] if isinstance(tp, dict) and tp.get("id")
        }:  # a work counts once for a topic it lists twice
            topics[tid] = topics.get(tid, 0) + 1
        r_ = doi_registrant(d)
        if r_:
            doi[r_] = doi.get(r_, 0) + 1
        if isinstance(c, int):
            cbc[c] = cbc.get(c, 0) + 1
    if total < n["keys"]:
        raise SystemExit(
            f"{total} works loaded, {n['keys']} are needed to draw the keys of a write cell at profile {profile}"
        )
    log(f"pass 1: {total} works, {len(type_year)} (type, year), {len(topics)} topics, {len(doi)} DOI prefixes")
    K, b = p["K"], rngs["bind"]

    def popular(counter, k, name, b=b):
        """k values of the counter that match at least `floor` works; a value below the floor is never drawn. A binding drawn on a size runs on every
        larger size (the sizes are nested prefixes of one pool), where its count can only grow."""
        keep = [x for x, c in counter.items() if c >= floor]
        if counter and not keep:
            raise SystemExit(f"{name}: no value matches {floor} works at {total} works loaded (profile {profile})")
        return _pick(b, keep, k)

    params = {"seed": seed, "profile": profile, "works": total, "K": K, "limits": LIMITS}
    params["D08"] = [{"type": t, "year": y} for t, y in popular(type_year, K, "D08")]
    # D09: a window of 2 percent of the works by rank of cited_by_count, from a seeded start
    vals = sorted(cbc.items())
    cum, run = [], 0
    for v, c in vals:
        run += c
        cum.append(run)
    allc = max(run, 1)

    def at(q):
        return vals[min(len(vals) - 1, bisect.bisect_left(cum, q * allc))][0]

    ranges = []
    for _ in range(K):
        q = b.random() * 0.9
        lo, hi = at(q), at(q + 0.02)
        ranges.append({"lo": lo, "hi": hi if hi > lo else lo + 1})
    params["D09"] = ranges
    params["D10"] = [{"status": s, "year": y} for s, y in popular(status_year, K, "D10")]
    params["D11"] = [{"topic": t} for t in popular(topics, K, "D11")]
    params["D12"] = [{}]
    params["D13"] = [{"prefix": x} for x in popular(doi, K, "D13")]
    params["D14"] = params["D17"] = [{}]
    own = random.Random(f"{seed}/bind-d14")  # their own draws: the older queries and D07a draw what they drew before
    # D16: a year whose works cite at least `floor` loaded works (the sample is a small part of the snapshot, so most references leave it)
    cited = {y: len(s) for y, s in cited_in_load(load_files, ids).items()}
    if profile == "micro" and not cited:  # the 6-work smoke pool may cite nothing inside itself: smoke only
        params["D16"] = [{"year": min(years)}]
    else:
        params["D16"] = [{"year": y} for y in popular(cited, K, "D16", own)]
        if not params["D16"]:
            raise SystemExit(f"D16: no loaded work cites another loaded work ({total} works, profile {profile})")
    # D15: a country whose answer differs from a match over two different elements, so that a database that does that is wrong
    same, cross = authors
    first = LIMITS["D15"]
    differs = {
        c: n for c, n in same.items() if c in extra and (n < first or extra[c] < ids_same[c].a[-1])
    }  # an id matched only across two elements lies inside the first 100, so the two readings give two answers
    params["D15"] = [{"country": c} for c in popular(differs, K, "D15", own)]
    if not params["D15"]:
        if profile != "micro":
            raise SystemExit(
                f"D15: no country tells a same-element match from a match over two elements ({total} works)"
            )
        params["D15"] = [{"country": "US"}]
    # D18: one publication year as a range of `publication_date`, the first day included and the first day of the next year excluded
    params["D18"] = [{"lo": f"{y}-01-01", "hi": f"{y + 1}-01-01"} for y in popular(date_years, K, "D18", own)]
    params["D19"] = [{"status": s, "year": y} for s, y in popular(status_year, K, "D19", own)]
    # D07a: (year, type, cited_by_count >= C) with C chosen so that d07a_lo to d07a_hi works match; combinations used once, a combination with no such C is skipped
    d07a, used = [], set()
    combos = sorted(cbc_by_ty)
    b.shuffle(combos)
    for key in combos:
        if len(d07a) >= 2 * n["d07a"]:  # the first half is D07a's, the second D20's, so no predicate is shared
            break
        vs = sorted(cbc_by_ty[key], reverse=True)
        lo, hi = d07a_lo, d07a_hi
        pick = None
        asc = vs[::-1]
        for m in range(min(len(vs), hi), 0, -1):  # the largest count <= hi whose cut value keeps the count in range
            c = vs[m - 1]
            cnt = len(asc) - bisect.bisect_left(asc, c)  # every work with cited_by_count >= c, ties included
            if lo <= cnt <= hi:
                pick = (c, cnt)
                break
        if pick and key not in used:
            used.add(key)
            d07a.append({"year": key[1], "type": key[0], "cbc_min": pick[0]})
    d07a, d20 = d07a[: n["d07a"]], d07a[n["d07a"] :]
    if len(d20) < n["d07a"]:
        if profile != "micro" and len(d07a) == n["d07a"]:
            raise SystemExit(f"D20: only {len(d20)} predicates of {n['d07a']} are left after D07a's")
        d20 = d07a  # the 6-work smoke pool has too few combinations
    params["D07a"] = d07a
    if len(d07a) < n["d07a"]:
        raise SystemExit(
            f"D07a: only {len(d07a)} predicates of {n['d07a']} match {d07a_lo} to {d07a_hi} works (too few (type, year) combinations at this size)"
        )
    # keys and values of the write cells
    golden = {}
    for q in ("D01", "D04a", "D04b", "D05", "D06", "D07b", "D21"):
        its = res[q].items()
        params[q] = {"keys": [i for i, _ in its]}
        for i, d in its:
            golden[i] = d
    wr = random.Random(f"{seed}/values")
    params["D04a"]["ops"] = [
        {"key": k, "status": wr.choice(OA_STATUS), "cited_by_count": wr.randrange(0, 10000)}
        for k in params["D04a"]["keys"]
    ]
    params["D04b"]["ops"] = [
        {"key": k, "i": 0, "value": not bool(golden[k]["authorships"][0].get("is_corresponding"))}
        for k in params["D04b"]["keys"]
    ]
    params["D05"]["ops"] = [
        {
            "key": k,
            "keyword": {
                "id": f"https://openalex.org/keywords/bench-{j}",
                "display_name": f"bench keyword {j}",
                "score": 0.5,
            },
        }
        for j, k in enumerate(params["D05"]["keys"])
    ]
    # D06: half the keys exist (reservoir), half are absent (works of the insert set that are not loaded)
    absent = []
    for j, (i, _, _) in enumerate(iter_docs(insert_files)):
        if j >= n["inserts"]:
            absent.append(i)
        if len(absent) >= n["absent"]:
            break
    if len(absent) < n["absent"]:
        raise SystemExit(f"the insert set holds {n['inserts'] + len(absent)} works, {n['insert_set']} are needed")
    existing = params["D06"]["keys"]
    ops10 = []
    for j in range(n["keys"]):
        k = absent.pop() if j % 2 == 1 and absent else existing[j]
        ops10.append(
            {
                "key": k,
                "cited_by_count": wr.randrange(0, 10000),
                "type": wr.choice(["article", "book-chapter", "dataset", "preprint"]),
                "exists": k in golden and k == existing[j],
            }
        )
    params["D06"]["ops"] = ops10
    params["D07b"]["ops"] = [{"key": k} for k in params["D07b"]["keys"]]
    params["D20"] = {"ops": [dict(b, status="bench_d20") for b in d20]}
    # D21: a whole new version per key, half of them absent. It lacks three fields that the loaded work has, which must be gone afterwards.
    ops21 = []
    for j, k in enumerate(params["D21"]["keys"]):
        key = f"https://openalex.org/Wbench21-{j}" if j % 2 == 1 else k
        doc = {f: v for f, v in golden[k].items() if f not in ("keywords", "open_access", "referenced_works")}
        ops21.append({"key": key, "doc": dict(doc, id=key, bench_version=2), "exists": key == k})
    params["D21"]["ops"] = ops21
    # pass 2: expected answers of the read bindings and the matches of D07a
    exp = expected_reads(load_files, params)
    params["expected"] = exp
    params["expected_d07a"] = exp.pop("D07a")
    params["expected_d20"] = exp.pop("D20")
    wanted = {i for ids_ in params["expected_d20"] for i in ids_}
    golden.update((i, d) for i, d, _ in iter_docs(load_files) if i in wanted)
    params["match_counts"] = exp.pop("counts")
    params["floor"], params["d07a_range"] = floor, [d07a_lo, d07a_hi]
    check_floors(params)
    log(f"pass 2 done; {len(golden)} golden works")
    return params, golden


def expected_reads(load_files, params):
    """The oracle: expected answers per read cell and binding (plain Python over the loaded works), and the ids each D07a predicate matches."""
    K = params
    d08 = {}
    for j, b in enumerate(K["D08"]):
        d08.setdefault((b["type"], b["year"]), []).append(j)
    d10 = {}
    for j, b in enumerate(K["D10"]):
        d10.setdefault(b["status"], []).append(j)
    d11 = {}
    for j, b in enumerate(K["D11"]):
        d11.setdefault(b["topic"], []).append(j)
    d13 = {}
    for j, b in enumerate(K["D13"]):
        assert b["prefix"] == "/".join(b["prefix"].split("/")[:4]) + "/", "the oracle handles registrant prefixes"
        d13.setdefault(b["prefix"], []).append(j)
    t04 = [TopN(LIMITS["D08"]) for _ in K["D08"]]
    t05 = [TopN(LIMITS["D09"]) for _ in K["D09"]]
    t06 = [TopN(LIMITS["D10"]) for _ in K["D10"]]
    t07 = [TopN(LIMITS["D11"]) for _ in K["D11"]]
    t13 = [TopN(LIMITS["D13"]) for _ in K["D13"]]
    cnt = {
        q: [0] * len(K[q]) for q in ("D08", "D09", "D10", "D11", "D13", "D15", "D18", "D19")
    }  # works that match each binding (the answers keep only the first of them)
    grp = {}
    d07 = {(b["year"], b["type"]): (j, b["cbc_min"]) for j, b in enumerate(K["D07a"])}
    m11 = [[] for _ in K["D07a"]]
    d20 = {(b["year"], b["type"]): (j, b["cbc_min"]) for j, b in enumerate(K["D20"]["ops"])}
    m20 = [[] for _ in K["D20"]["ops"]]
    topic_n = {}  # D14: topic id -> [entries, sum of cited_by_count]
    t15 = [TopN(LIMITS["D15"]) for _ in K["D15"]]
    kind = {}  # D16: id -> type of every loaded work
    refs = [set() for _ in K["D16"]]
    sources = {}  # D17: type -> distinct source ids
    d18 = [{} for _ in K["D18"]]
    for i, d, _ in iter_docs(load_files):
        t, y, c = d.get("type"), d.get("publication_year"), d.get("cited_by_count")
        hit20 = d20.get((y, t))
        if hit20 and c is not None and c >= hit20[1]:
            m20[hit20[0]].append(i)
        if t is not None and y is not None:
            for j in d08.get((t, y), ()):
                cnt["D08"][j] += 1
                t04[j].add((-(c if c is not None else -1), i))
            hit = d07.get((y, t))
            if hit and c is not None and c >= hit[1]:
                m11[hit[0]].append(i)
        kind[i] = t
        for x in d.get("topics") or []:
            a = topic_n.setdefault(x["id"], [0, 0])
            a[0] += 1
            a[1] += c or 0
        matched = (set(), set())
        corresponding_in(d, matched)
        for j, b in enumerate(K["D15"]):
            if b["country"] in matched[0]:
                cnt["D15"][j] += 1
                t15[j].add(i)
        for j, b in enumerate(K["D19"]):
            if g(d, "open_access", "oa_status") == b["status"] and y is not None and y >= b["year"]:
                cnt["D19"][j] += 1
        for j, b in enumerate(K["D16"]):
            if y == b["year"]:
                refs[j].update(d.get("referenced_works") or [])
        src = source_id(d)
        if src is not None:
            sources.setdefault(t, set()).add(src)
        date = d.get("publication_date")
        if date is not None:
            for j, b in enumerate(K["D18"]):
                if b["lo"] <= date < b["hi"]:
                    cnt["D18"][j] += 1
                    key = (date[:7], t)
                    d18[j][key] = d18[j].get(key, 0) + 1
        if c is not None:
            for j, b in enumerate(K["D09"]):
                if b["lo"] <= c < b["hi"]:
                    cnt["D09"][j] += 1
                    t05[j].add(i)
        s = g(d, "open_access", "oa_status")
        if s is not None and y is not None:
            for j in d10.get(s, ()):
                if y >= K["D10"][j]["year"]:
                    cnt["D10"][j] += 1
                    t06[j].add((i, c))
        for tp in {x.get("id") for x in (d.get("topics") or []) if isinstance(x, dict)}:
            for j in d11.get(tp, ()):
                cnt["D11"][j] += 1
                t07[j].add(i)
        r_ = doi_registrant(d)
        if r_ in d13:
            for j in d13[r_]:
                cnt["D13"][j] += 1
                t13[j].add(i)
        if t is not None:
            a = grp.setdefault(t, [0, 0])
            a[0] += 1
            a[1] += c or 0
    out = {
        "D08": [[i for _, i in t.a] for t in t04],
        "D09": [t.a for t in t05],
        "D10": [
            [{"id": i, "oa_status": K["D10"][j]["status"], "cited_by_count": c} for i, c in t.a]
            for j, t in enumerate(t06)
        ],
        "D11": [t.a for t in t07],
        "D12": [[{"type": t, "count": a[0], "sum": a[1], "avg": a[1] / a[0]} for t, a in sorted(grp.items())]],
        "D13": [t.a for t in t13],
        "D14": [
            [
                {"topic": k, "works": a[0], "citations": a[1]}
                for k, a in sorted(topic_n.items(), key=lambda x: (-x[1][0], x[0]))[:TOP_TOPICS]
            ]
        ],
        "D15": [t.a for t in t15],
        "D16": [],
        "D17": [
            [
                {"type": t, "sources": n}
                for t, n in sorted(((t, len(s)) for t, s in sources.items()), key=lambda x: (-x[1], x[0]))
            ]
        ],
        "D18": [
            [
                {"month": m, "type": t, "count": n}
                for (m, t), n in sorted(groups.items(), key=lambda x: (x[0][0], -x[1], x[0][1]))
            ]
            for groups in d18
        ],
        "D19": [],
        "D07a": m11,
        "D20": m20,
    }
    out["D19"] = list(cnt["D19"])
    cited_counts = []
    for s in refs:
        by = {}
        for r in s:
            if r in kind:
                by[kind[r]] = by.get(kind[r], 0) + 1
        out["D16"].append([{"type": t, "count": n} for t, n in sorted(by.items(), key=lambda x: (-x[1], x[0]))])
        cited_counts.append(sum(by.values()))
    out["counts"] = dict(cnt, D07a=[len(m) for m in m11], D20=[len(m) for m in m20])
    if params.get("profile") != "micro":
        out["counts"]["D16"] = cited_counts  # the floor of D16 is on the works cited, not on the works that cite
    return out


def cited_in_load(load_files, ids):
    """{publication year: the loaded works that a work of that year cites}, for the draw of D16. A reference to a work outside the loaded set joins to nothing."""
    out = {}
    for _, d, _ in iter_docs(load_files):
        y = d.get("publication_year")
        hit = [r for r in d.get("referenced_works") or [] if r in ids]
        if y is not None and hit:
            out.setdefault(y, set()).update(hit)
    return out


def corresponding_in(d, countries):
    """The countries of the elements of `authorships` with `is_corresponding` true (`same`: one element holds both), and, apart, whether any element is corresponding and
    which countries any element holds (`cross`: what a match over two different elements would accept)."""
    same, anywhere, any_true = set(), set(), False
    for a in d.get("authorships") or []:
        anywhere.update(a.get("countries") or [])
        if a.get("is_corresponding") is True:
            any_true = True
            same.update(a.get("countries") or [])
    countries[0].update(same)
    if any_true:
        countries[1].update(anywhere)


def source_id(d):
    return g(d, "primary_location", "source", "id")


def check_floors(params):
    """Stops when a drawn read binding matches fewer works than its floor, or a D07a predicate falls outside its range (design 3.3). Counts are `params["match_counts"]`."""
    floor, (lo, hi) = params["floor"], params["d07a_range"]
    bad = []
    for q, ns in params["match_counts"].items():
        for j, n in enumerate(ns):
            if (
                (not lo <= n <= hi)
                if q in ("D07a", "D20")
                else n < floor and not (q == "D15" and params["profile"] == "micro")
            ):
                b = params[q]["ops"][j] if q == "D20" else params[q][j]
                bad.append(f"{q} {json.dumps(b, sort_keys=True)} matches {n}")
    if bad:
        raise SystemExit(
            f"{len(bad)} drawn bindings are outside their rule (floor {floor}, D07a {lo} to {hi}): " + "; ".join(bad)
        )


# ---------------------------------------------------------------- synthetic works (tests and smoke only, never a study input)

_TYPES = ["article", "book-chapter", "dataset", "preprint", "review", "book"]
_TOPICS = [f"https://openalex.org/T{10000 + i}" for i in range(12)]
_REG = ["1016", "1007", "1038", "1371", "21825"]


def _synth_refs(i):
    """References of a synthetic work, to earlier works and sometimes outside the set, from a generator of its own (a third of the works cite nothing)."""
    r = random.Random(f"refs/{i}")
    n = r.randrange(0, 6) if r.random() > 0.3 else 0
    return [f"https://openalex.org/W{9_000_000 + x}" for x in sorted({r.randrange(0, i + 50) for _ in range(n)})]


def _synth_location(i):
    r = random.Random(f"location/{i}")
    x = r.random()
    if x < 0.1:
        return None
    return {"source": None if x < 0.2 else {"id": f"https://openalex.org/S{r.randrange(40)}", "display_name": "s"}}


def _synth_date(i, year):
    r = random.Random(f"date/{i}")
    return f"{year}-{r.randrange(1, 13):02d}-{r.randrange(1, 29):02d}"


def _synth_countries(i, j):
    r = random.Random(f"countries/{i}/{j}")
    return sorted(r.sample(["DE", "KR", "NL", "US"], r.randrange(0, 3)))


def synth_work(i, rng, years=4):
    """One work shaped like an OpenAlex record (nested objects, arrays, explicit nulls, empty arrays). Labelled synthetic: it is not OpenAlex data."""
    wid = f"https://openalex.org/W{9_000_000 + i}"
    has_doi = rng.random() < 0.8
    year = random.Random(f"year/{i}").randrange(2015, 2015 + years)
    kws = [
        {
            "id": f"https://openalex.org/keywords/k{rng.randrange(50)}",
            "display_name": f"k{rng.randrange(50)}",
            "score": round(rng.random(), 3),
        }
        for _ in range(rng.randrange(0, 5))
    ]
    auth = [
        {
            "author": {"id": f"https://openalex.org/A{rng.randrange(10**6)}", "display_name": f"A B{j}", "orcid": None},
            "author_position": "first" if j == 0 else "middle",
            "is_corresponding": rng.random() < 0.3,
            "countries": _synth_countries(i, j),
            "affiliations": [],
        }
        for j in range(rng.randrange(0, 4))
    ]
    tps = [
        {
            "id": t,
            "display_name": "topic",
            "score": round(rng.random(), 4),
            "field": {"id": "https://openalex.org/fields/12", "display_name": "x"},
        }
        for t in rng.sample(_TOPICS, rng.randrange(0, 4))
    ]
    return {
        "id": wid,
        "doi": f"https://doi.org/10.{rng.choice(_REG)}/syn.{i}" if has_doi else None,
        "title": f"Synthetic work {i}",
        "type": rng.choice(_TYPES),
        "publication_year": year,
        "cited_by_count": int(rng.paretovariate(1.2)) - 1,
        "ids": {
            "openalex": wid,
            "doi": f"https://doi.org/10.{rng.choice(_REG)}/syn.{i}" if has_doi else None,
            "mag": str(i),
        },
        "open_access": {
            "is_oa": False,
            "oa_status": rng.choice(OA_STATUS),
            "any_repository_has_fulltext": False,
            "oa_url": None,
        },
        "authorships": auth,
        "keywords": kws,
        "topics": tps,
        "concepts": [],
        "abstract_inverted_index": None,
        "counts_by_year": [],
        "referenced_works": _synth_refs(i),
        "publication_date": _synth_date(i, year),
        "primary_location": _synth_location(i),
        "fwci": round(rng.random() * 3, 6) if rng.random() < 0.5 else None,
        "is_retracted": False,
        "language": "en",
    }


def write_synthetic(root, n_load, n_insert, seed=1, parts=4, years=4):
    """A data root of synthetic works in `parts` gzip files per part (load, insert), with its manifest. Deterministic for the seed."""
    rng = random.Random(seed)
    for part, n in (("load", n_load), ("insert", n_insert)):
        os.makedirs(os.path.join(root, part), exist_ok=True)
        offs = 0 if part == "load" else n_load
        per = max(1, math.ceil(n / parts))
        for k in range(parts):
            lo, hi = k * per, min(n, (k + 1) * per)
            with (
                open(os.path.join(root, part, f"part_{k:04d}.jsonl.gz"), "wb") as raw,
                gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as gz,
            ):
                for i in range(lo, hi):
                    gz.write((json.dumps(synth_work(offs + i, rng, years), separators=(",", ":")) + "\n").encode())
    return write_manifest(root)
