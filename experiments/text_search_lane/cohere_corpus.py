"""Write the Cohere Wikipedia text corpus of the text search lane (design 3.7, humemai/mmdbbench#476).

The first 1,000,000 passages of the `en` configuration of CohereLabs/wikipedia-2023-11-embed-multilingual-v3 (shards en/0000 to en/0009, 100,000 rows each), as a BEIR-shaped
`corpus.jsonl` with `_id`, `title`, `text` and `metadata`. Each shard is checked against the LFS sha256 the Hub lists before a row is read; a mismatch stops the program.

    uv run --no-project --with pyarrow python -I cohere_corpus.py OUTDIR

Writes OUTDIR/raw/NNNN.parquet (kept, so a rerun downloads nothing), OUTDIR/cohere/corpus.jsonl and OUTDIR/cohere/corpus.sha256. Untimed: network and one core.
"""

import hashlib
import json
import os
import sys
import urllib.request

sys.path.insert(
    0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)  # `python -I` leaves the script folders out
from net_retry import retried  # noqa: E402

REPO = "CohereLabs/wikipedia-2023-11-embed-multilingual-v3"
SHARDS = 10
ROWS = 1_000_000


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 22), b""):
            h.update(chunk)
    return h.hexdigest()


def main(out):
    import pyarrow.parquet as pq

    raw = os.path.join(out, "raw")
    os.makedirs(raw, exist_ok=True)
    os.makedirs(os.path.join(out, "cohere"), exist_ok=True)
    tree = f"https://huggingface.co/api/datasets/{REPO}/tree/main/en?limit=1000"

    def listing():
        with urllib.request.urlopen(tree, timeout=120) as r:
            return json.load(r)

    oids = {x["path"].split("/")[-1]: x["lfs"]["oid"] for x in retried(listing, tree) if "lfs" in x}
    names = [f"{i:04d}.parquet" for i in range(SHARDS)]
    for n in names:
        p = os.path.join(raw, n)
        if not (os.path.exists(p) and sha256_of(p) == oids[n]):
            url = f"https://huggingface.co/datasets/{REPO}/resolve/main/en/{n}"
            try:
                retried(lambda url=url, p=p: urllib.request.urlretrieve(url, p + ".part"), url)
                os.replace(p + ".part", p)
            finally:
                if os.path.exists(p + ".part"):
                    os.remove(p + ".part")
        got = sha256_of(p)
        if got != oids[n]:
            raise SystemExit(f"{n}: sha256 {got}, the Hub lists {oids[n]}")
    n_rows, ids = 0, set()
    dest = os.path.join(out, "cohere", "corpus.jsonl")
    with open(dest + ".part", "w", encoding="utf-8") as fh:
        for n in names:
            for b in pq.ParquetFile(os.path.join(raw, n)).iter_batches(
                batch_size=20000, columns=["_id", "title", "text"]
            ):
                for r in b.to_pylist():
                    if n_rows >= ROWS:
                        break
                    ids.add(r["_id"])
                    fh.write(
                        json.dumps(
                            {"_id": r["_id"], "title": r["title"], "text": r["text"], "metadata": {}},
                            ensure_ascii=False,
                        )
                        + "\n"
                    )
                    n_rows += 1
    if n_rows != ROWS or len(ids) != ROWS:
        raise SystemExit(f"{n_rows} rows and {len(ids)} distinct ids, expected {ROWS} of each")
    os.replace(dest + ".part", dest)
    digest = sha256_of(dest)
    with open(os.path.join(out, "cohere", "corpus.sha256"), "w") as fh:
        fh.write(f"{digest}  corpus.jsonl\n")
    print(f"{ROWS} rows, {os.path.getsize(dest)} bytes, sha256 {digest}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(sys.argv[1])
