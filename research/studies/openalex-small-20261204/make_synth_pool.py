#!/usr/bin/env python3
"""A SYNTHETIC pool for the laptop test of this kit (never data of a study, never published). Shaped like the finished pass's pool: pool/<part>.jsonl.gz
(gzip JSON lines, only works whose rank hash is below the sampler's pool threshold, so the sealed rank rule holds), pool_summary.json, verify.log and
pool.sha256 as the sampler's own verify_pool.py writes them (that script is run on the fixture, via --verify-pool). Works look like OpenAlex records
(nested objects and arrays, explicit nulls, empty arrays, missing keys); ids are W9000000000 and up.
Run: uv run --no-project python -I make_synth_pool.py --manifest manifest.json --out DIR --parts 0-5 --works 12000 --verify-pool PATH/verify_pool.py"""
import argparse, gzip, json, os, random, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sample_works as sw  # noqa: E402

TYPES = ["article", "article", "article", "book-chapter", "dataset", "preprint", "review", "book", "dissertation", "letter", "paratext", "erratum"]
OA = ["gold", "green", "hybrid", "bronze", "closed", "closed", "diamond"]
TOPICS = ["https://openalex.org/T%d" % (10000 + i) for i in range(60)]
CONCEPTS = ["https://openalex.org/C%d" % (100000 + i) for i in range(300)]
REG = ["1016", "1007", "1038", "1371", "21825", "1093", "1111", "5281", "3390", "1002", "1145", "1080"]


def work(i, rng):
    wid = "https://openalex.org/W%d" % i
    r = rng.random
    doi = "https://doi.org/10.%s/syn.%d" % (rng.choice(REG), i)
    w = {"id": wid, "doi": doi if r() < .8 else None, "title": "Synthetic work %d" % i, "display_name": "Synthetic work %d" % i,
         "ids": {"openalex": wid, **({"doi": doi} if r() < .8 else {}), "mag": str(i)}}
    w["publication_year"] = rng.randrange(1960, 2026) if r() > .002 else None
    w["language"] = rng.choice(["en", "en", "en", "de", "fr", "es", "zh"]) if r() < .7 else None
    t = rng.choice(TYPES)
    if r() < .003:
        t = None
    w["type"] = t
    w["cited_by_count"] = int(rng.paretovariate(1.1)) - 1 if r() > .001 else None
    w["authorships"] = [{"author": {"id": "https://openalex.org/A%d" % rng.randrange(10 ** 7), "display_name": "A B", "orcid": None},
                         "author_position": "first" if j == 0 else "middle", "is_corresponding": r() < .3, "countries": [], "institutions": []}
                        for j in range(rng.randrange(1, 6) if r() > .1 else 0)]
    w["topics"] = [{"id": tp, "display_name": "topic", "score": round(r(), 4)} for tp in rng.sample(TOPICS, rng.randrange(0, 4))] if r() > .05 else []
    w["concepts"] = [{"id": c, "display_name": "concept", "level": 1, "score": round(r(), 3)} for c in rng.sample(CONCEPTS, rng.randrange(0, 6))]
    w["keywords"] = [{"id": "https://openalex.org/keywords/k%d" % rng.randrange(80), "display_name": "k", "score": round(r(), 3)} for _ in range(rng.randrange(0, 5))]
    w["open_access"] = {"is_oa": False, "oa_status": rng.choice(OA), "oa_url": None} if r() > .01 else None
    w["primary_location"] = {"id": "10.0/x", "is_oa": False, "source": {"id": "https://openalex.org/S1", "display_name": "J"}} if r() > .07 else None
    w["abstract_inverted_index"] = {("word%d" % k): [k] for k in range(rng.randrange(50, 400))} if r() < .4 else (None if r() < .9 else {})
    w["referenced_works"] = ["https://openalex.org/W%d" % rng.randrange(10 ** 9) for _ in range(rng.randrange(0, 40))]
    if r() < .02:
        del w["language"]
    return w


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--parts", required=True, help="manifest indexes, e.g. 0-5")
    ap.add_argument("--works", type=int, required=True)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--verify-pool", required=True)
    a = ap.parse_args()
    man = json.load(open(a.manifest))
    idx = []
    for p in a.parts.split(","):
        lo, _, hi = p.partition("-")
        idx += list(range(int(lo), int(hi or lo) + 1))
    names = [sw.part_name(man["files"][i]["url"]) for i in idx]
    thr = sw.threshold(4_200_000, man["record_count"])
    rng = random.Random(a.seed)
    pool = os.path.join(a.out, "pool")
    os.makedirs(pool, exist_ok=True)
    buckets = {n: [] for n in names}
    n, cand = 0, 9_000_000_000
    while n < a.works:
        cand += 1
        if sw.work_hash("https://openalex.org/W%d" % cand) < thr:
            buckets[names[rng.randrange(len(names))]].append(json.dumps(work(cand, rng), separators=(",", ":")).encode())
            n += 1
    for i, nm in zip(idx, names):
        lines = buckets[nm]
        with gzip.GzipFile(filename="", fileobj=open(os.path.join(pool, nm + ".jsonl.gz"), "wb"), mode="wb", compresslevel=6, mtime=0) as g:
            for ln in lines:
                g.write(ln + b"\n")
        f = man["files"][i]
        raw = sum(len(x) + 1 for x in lines)
        json.dump(dict(part=nm, compressed_bytes=f["meta"]["content_length"], lines=f["meta"]["record_count"], selected=len(lines), selected_uncompressed_bytes=raw,
                       manifest_bytes=f["meta"]["content_length"], manifest_records=f["meta"]["record_count"], bytes_match=True, records_match=True,
                       compressed_sha256="0" * 64, synthetic=True), open(os.path.join(pool, nm + ".json"), "w"))
    subprocess.run([sys.executable, "-I", a.verify_pool, "--manifest", a.manifest, "--pool", pool, "--out", a.out, "--parts", ",".join(map(str, idx))], check=True)
    print("synthetic pool: %d works in %d parts below %s" % (n, len(names), a.out))


if __name__ == "__main__":
    main()
