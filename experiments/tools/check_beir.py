"""Check the two BEIR zips of the text lane as downloaded (humemai/mmdbbench#338).

BEIR publishes one zip per dataset and its README lists the MD5 of each zip. This tool reads the zips as they are served, with the standard library only,
and compares them with `datasets/manifest.json` (entries `beir-nq` and `beir-hotpotqa`) and with the published counts:

    uv run --no-project python -I experiments/tools/check_beir.py --nq mmdb-data/beir-nq/nq.zip --hotpotqa mmdb-data/beir-hotpotqa/hotpotqa.zip

Either option may be left out. For each zip: the MD5 equals the one of the BEIR README, the SHA-256 equals the manifest, every member (the corpus, the
queries and the qrels) has the pinned size, line count and SHA-256, the corpus has the published number of passages (the README says 2.68M and 5.23M, the exact
count is the pin), the test qrels name exactly the published number of test queries (3,452 and 7,405), and every query and passage id of the test qrels exists
in `queries.jsonl` and `corpus.jsonl`. Exit status 0 when every check passed, 1 otherwise.
"""

import argparse
import hashlib
import json
import os
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
MANIFEST = os.path.join(os.path.dirname(os.path.dirname(HERE)), "datasets", "manifest.json")
TEST_QUERIES = {
    "nq": 3452,
    "hotpotqa": 7405,
}  # the BEIR README table (Queries column), also the unique query ids of qrels/test.tsv
FAILURES = []


def fail(msg):
    FAILURES.append(msg)
    print("FAIL " + msg, flush=True)
    if os.environ.get("GITHUB_ACTIONS"):
        print("::error::" + msg)


def file_hashes(path):
    sha, md5, n = hashlib.sha256(), hashlib.md5(), 0
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            sha.update(b)
            md5.update(b)
            n += len(b)
    return n, sha.hexdigest(), md5.hexdigest()


def check(name, entry, path):
    zf = [f for f in entry["files"] if f["kind"] == "download"][0]
    n, sha, md5 = file_hashes(path)
    if n != zf["bytes"]:
        fail(f"{name}.zip: {n} bytes, the manifest says {zf['bytes']}")
    if sha != zf["sha256"]:
        fail(f"{name}.zip: SHA-256 {sha}, the manifest says {zf['sha256']}")
    if md5 != zf["md5"]:
        fail(f"{name}.zip: MD5 {md5} is not the BEIR README MD5 {zf['md5']}")
    z = zipfile.ZipFile(path)
    want = {m["name"]: m for m in zf["members"]}
    got = {i.filename for i in z.infolist() if not i.is_dir()}
    if got != set(want):
        fail(f"{name}.zip: members {sorted(got)} are not the pinned {sorted(want)}")
    ids = {"corpus": set(), "queries": set()}
    qrels = {}
    for member, m in want.items():
        sha, lines = hashlib.sha256(), 0
        with z.open(member) as f:
            for ln in f:
                sha.update(ln)
                lines += 1
                base = member.split("/")[-1]
                if base == "corpus.jsonl":
                    ids["corpus"].add(json.loads(ln)["_id"])
                elif base == "queries.jsonl":
                    ids["queries"].add(json.loads(ln)["_id"])
                elif member.endswith("qrels/test.tsv") and lines > 1:
                    q, c, _ = ln.decode().rstrip("\n").split("\t")
                    qrels.setdefault(q, set()).add(c)
        if (z.getinfo(member).file_size, lines, sha.hexdigest()) != (m["bytes"], m["lines"], m["sha256"]):
            fail(
                f"{name}/{member}: {z.getinfo(member).file_size} bytes, {lines} lines, SHA-256 {sha.hexdigest()}; pinned {m['bytes']}, {m['lines']}, {m['sha256']}"
            )
    if len(qrels) != TEST_QUERIES[name]:
        fail(f"{name}: the test qrels name {len(qrels)} queries, the BEIR README says {TEST_QUERIES[name]}")
    miss_q = [q for q in qrels if q not in ids["queries"]]
    miss_c = [c for cs in qrels.values() for c in cs if c not in ids["corpus"]]
    if miss_q or miss_c:
        fail(
            f"{name}: {len(miss_q)} test queries are not in queries.jsonl, {len(miss_c)} judged passages are not in corpus.jsonl"
        )
    print(
        f"{name}: zip {n} bytes, md5 {md5}, {len(ids['corpus'])} passages, {len(ids['queries'])} queries, {len(qrels)} test queries, "
        f"{sum(len(c) for c in qrels.values())} judgements",
        flush=True,
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nq")
    ap.add_argument("--hotpotqa")
    a = ap.parse_args()
    ds = {d["id"]: d for d in json.load(open(MANIFEST, encoding="utf-8"))["datasets"]}
    given = {"nq": a.nq, "hotpotqa": a.hotpotqa}
    if not any(given.values()):
        ap.error("give --nq and/or --hotpotqa")
    for name, did in (("nq", "beir-nq"), ("hotpotqa", "beir-hotpotqa")):
        if given[name]:
            check(name, ds[did], given[name])
    print("FAIL: %d" % len(FAILURES) if FAILURES else "OK", flush=True)
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
