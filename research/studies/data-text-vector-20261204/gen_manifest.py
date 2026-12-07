"""Writes manifest.json of the kit data-text-vector-20261204 from (a) the finished files' records in inputs/ (the repo's datasets/manifest.json of 2026-12-02 and the
result JSON of kit tiervec-download-large-20261203, copied from the mini) and (b) a HEAD request to every source URL (size, ETag, Last-Modified, Content-MD5), (c) the
public Hugging Face tree API of the pinned COLD revision (size and LFS sha256 per part) and the public keyless Semantic Scholar sample files, which are fetched here
(under 1 MB) so that their sha256 is recorded. No number is typed: sizes, checksums and counts come from those sources. Run on the laptop, once:
    uv run --no-project python -I gen_manifest.py
Network only, no cores worth mentioning. Not part of a queue claim."""
import base64, hashlib, json, os, sys, urllib.request, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
UA = {"User-Agent": "mmdbbench-data-kit/1"}
COMP = "https://comp21storage.z5.web.core.windows.net"
COLD_REV = "5d8d0d8457ef63b6463af9737da21d3badd924ad"   # harvard-lil/cold-cases main as read on 2026-12-04 (last modified 2024-03-26)
CL = "https://com-courtlistener-storage.s3-us-west-2.amazonaws.com/bulk-data"
CL_DATE = "2026-09-30"
S2 = "https://s3-us-west-2.amazonaws.com/ai2-s2ag"


def req(url, method="GET", headers=None):
    return urllib.request.urlopen(urllib.request.Request(url, method=method, headers={**UA, **(headers or {})}), timeout=60)


def head(url):
    with req(url, "HEAD") as r:
        h = {k.lower(): v for k, v in r.headers.items()}
    out = {"content_length": int(h["content-length"]), "etag": h.get("etag"), "last_modified": h.get("last-modified")}
    for k in ("content-md5", "x-ms-blob-content-md5"):
        if h.get(k):
            out["md5_hex"] = base64.b64decode(h[k]).hex()
            out["md5_scope"] = "whole blob at the host"
    return out


def entry(rel, url, expect_sha=None, expect_bytes=None, **kw):
    h = head(url)
    if expect_bytes is not None and h["content_length"] != expect_bytes:
        sys.exit(f"{rel}: host says {h['content_length']} bytes, expected {expect_bytes}")
    e = {"rel": rel, "url": url, "bytes": h["content_length"], "sha256": expect_sha, "host": h}
    e.update(kw)
    return e


def main():
    repo = json.load(open(f"{HERE}/inputs/repo_datasets_manifest.json"))
    big = {}
    for n in ("answers", "wiki", "caselaw"):
        for f in json.load(open(f"{HERE}/inputs/{n}.json"))["files"]:
            assert f["status"] == "OK"
            big[f["file"]] = f
    P = {}
    # 1. verify-vectors: files already on the mini (the small size of 2026-12-02 and the large files of kit tiervec-download-large-20261203)
    vv = []
    # the small files: the repo manifest keeps the URL of the whole file for the base prefixes (range 0..N); read it
    for d in repo["datasets"]:
        if d["id"] not in ("wiki-cohere-768", "caselaw-1536"):
            continue
        for f in d["files"]:
            url = f["url"]
            e = {"rel": f["path"], "url": url, "bytes": f["bytes"], "sha256": f["sha256"], "source": "datasets/manifest.json of 2026-12-02"}
            for k in ("range", "host_md5", "count", "dim", "header_count_on_disk", "whole_file_bytes"):
                if k in f:
                    e[k] = f[k]
            vv.append(e)
    for rel, f in big.items():
        vv.append({"rel": rel, "url": f["url"], "bytes": f["bytes"], "sha256": f["sha256"], "md5": f["md5"], "host_md5_header": f.get("host_md5_header"),
                   "source": "result JSON of kit tiervec-download-large-20261203 (2026-12-03)"})
    P["verify-vectors"] = {"issue": "humemai/mmdbbench#342", "dest": "VEC", "files": vv}
    # 2. caselaw-aux: the single-vector files of the Big-ANN release that the filtered and lifecycle arms need and that are not on the mini yet
    base = f"{COMP}/caselaw/single_vector"
    aux = ["caselaw_base_metadata.jsonl", "caselaw_query_metadata.jsonl", "caselaw_query_filters.jsonl", "caselaw_gt_filtered.bin", "caselaw_gt_filtered_1M.bin",
           "caselaw_gt_filtered_100K.bin"] + [f"{b}/{n}" for b in ("low", "medium", "high") for n in ("query.bin", "GT.bin", "query_filters.jsonl")]
    P["caselaw-aux"] = {"issue": "humemai/mmdbbench#342", "dest": "VEC/caselaw-1536",
                        "files": [entry(a, f"{base}/{a}") for a in aux]}
    # 3. BEIR
    for n, md5 in (("nq", "d4d3d2e48787a744b6f6e691ff534307"), ("hotpotqa", "f412724f78b0d91183a0e86805e16114")):
        P[f"beir-{n}"] = {"issue": "humemai/mmdbbench#338", "dest": f"TEXT/beir/{n}", "md5_expected": md5, "md5_source": "BEIR README (beir-cellar/beir, main, read 2026-12-04)",
                          "files": [entry(f"{n}.zip", f"https://public.ukp.informatik.tu-darmstadt.de/thakur/BEIR/datasets/{n}.zip", None, None, md5=md5)]}
    P["beir-nq"]["expect"] = {"corpus_lines": 2681468, "test_queries": 3452, "source": "docs/next-design.md 3.7 and the BEIR README table"}
    P["beir-hotpotqa"]["expect"] = {"corpus_lines": 5233329, "test_queries": 7405, "source": "docs/next-design.md 3.7 and the BEIR README table"}
    # 4. CourtListener citation map
    P["courtlistener"] = {"issue": "humemai/mmdbbench#342", "dest": f"GRAPH/courtlistener-{CL_DATE}",
                          "files": [entry(f"citation-map-{CL_DATE}.csv.bz2", f"{CL}/citation-map-{CL_DATE}.csv.bz2"), entry(f"schema-{CL_DATE}.sql", f"{CL}/schema-{CL_DATE}.sql")]}
    # 5. COLD cases parts (Hugging Face, pinned revision): the id and opinion_id columns for the join, or the whole files
    with req(f"https://huggingface.co/api/datasets/harvard-lil/cold-cases/tree/{COLD_REV}") as r:
        tree = json.load(r)
    parts = [{"rel": t["path"], "url": f"https://huggingface.co/datasets/harvard-lil/cold-cases/resolve/{COLD_REV}/{t['path']}", "bytes": t["size"], "sha256": t["lfs"]["oid"],
              "source": "Hugging Face LFS oid (sha256) of the pinned revision"} for t in tree if t["path"].endswith(".parquet")]
    assert len(parts) == 32, len(parts)
    P["cold-ids"] = {"issue": "humemai/mmdbbench#342", "dest": f"GRAPH/cold-{COLD_REV[:8]}", "revision": COLD_REV, "files": parts}
    P["cold-full"] = {"issue": "humemai/mmdbbench#342", "dest": f"GRAPH/cold-{COLD_REV[:8]}/parts", "revision": COLD_REV, "files": parts}
    P["join-probe"] = {"issue": "humemai/mmdbbench#342", "dest": "-", "files": []}
    # 6. Semantic Scholar: the public keyless sample files (fetched here, hashed), the key-gated listing
    man = req(f"{S2}/samples/MANIFEST.txt").read().decode().split()
    sm = []
    for rel in man:
        b = req(f"{S2}/{rel}").read()
        sm.append({"rel": rel, "url": f"{S2}/{rel}", "bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()})
    P["s2-sample"] = {"issue": "humemai/mmdbbench#342", "dest": "GRAPH/s2-sample", "files": sm}
    P["s2-listing"] = {"issue": "humemai/mmdbbench#342", "dest": "-", "files": [], "datasets": ["papers", "abstracts", "citations", "embeddings-specter_v2", "paper-ids"],
                       "needs": "an S2 API key file (S2_API_KEY_FILE); the Datasets API answers 401 without a key (checked keyless on 2026-12-04)"}
    out = {"kit": "data-text-vector-20261204", "generated": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"), "cold_revision": COLD_REV,
           "s2_release": "2026-11-24", "phases": P}
    json.dump(out, open(f"{HERE}/manifest.json", "w"), indent=1)
    print({k: (len(v["files"]), sum(f["bytes"] for f in v["files"])) for k, v in P.items()})


main()
