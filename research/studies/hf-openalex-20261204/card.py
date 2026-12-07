#!/usr/bin/env python3
"""Write stage/README.md. Every number comes from stats.json (prep.py, after its checks) and the staged files. Run: card.py RESULTS_DIR"""
import gzip, hashlib, json, os, sys

OUT = sys.argv[1]  # results/$OUT: holds stage/ and stats.json (written by prep.py)
ST = f"{OUT}/stage"
st = json.load(open(f"{OUT}/stats.json"))
SEED = os.environ["OA_SEED"]
n = lambda x: f"{x:,}"
gb = lambda x: f"{x / 1e9:.2f} GB"

# the worked example: first row of pool_ids.tsv.gz, recomputed here
with gzip.open(f"{ST}/ids/pool_ids.tsv.gz", "rt") as f:
    f.readline()
    ex_id, ex_rank, ex_part = f.readline().rstrip("\n").split("\t")
calc = hashlib.sha256(f"{SEED}|{ex_id}".encode()).digest()[:8].hex()
assert calc == ex_rank, (calc, ex_rank)
nids, nidl = st["small"]["works"], st["large"]["works"]  # prep.py proved the id files equal the works in small/ and large/ and sorted
thr = st["thr"]
assert int(thr, 16) == (st["large_pool_target"] << 64) // st["snapshot_records"]
s, l = st["small"], st["large"]
ex_file = f"{ex_part}.jsonl.gz"
assert os.path.exists(f"{ST}/large/{ex_file}")
first_small = sorted(os.listdir(f"{ST}/small"))[0]
last_small = sorted(os.listdir(f"{ST}/small"))[-1]

card = f"""---
license: cc0-1.0
pretty_name: MMDBBench OpenAlex works (small and large)
size_categories:
  - 1M<n<10M
tags:
  - openalex
  - scholarly-works
  - benchmark
  - database
  - json
  - jsonl
  - documents
viewer: false
---

# MMDBBench OpenAlex works, small and large

A deterministic sample of [OpenAlex](https://openalex.org) works (release 2026-10-14), made to benchmark document databases. It comes in two sizes: **small**, {n(s['works'])} works, and **large**, {n(l['works'])} works. Small is a subset of large. Every record is the JSON line OpenAlex published, byte for byte.

The sample is the document dataset of [MMDBBench](https://github.com/humemai/mmdbbench), a benchmark of memory-oriented database engines. Nothing here is specific to one engine: the files are plain gzip-compressed JSON Lines.

## Files

| Path | What it is | Files | Works | Size on disk |
|---|---|---:|---:|---:|
| `small/` | the small size, `{first_small}` to `{last_small}`, {n(st['small_per_file'])} works per file | {st['small_files']} | {n(s['works'])} | {gb(st['small_gz'])} ({n(st['small_gz'])} bytes) |
| `large/` | the large size, one file per OpenAlex snapshot part, named `<updated_date>_part_<NNNN>.jsonl.gz` (for example `{ex_file}`) | {n(st['large_files'])} | {n(l['works'])} | {gb(st['large_gz'])} ({n(st['large_gz'])} bytes) |
| `ids/ids_small.txt.gz` | the ids of the small size, one per line, sorted as strings | 1 | {n(nids)} | {n(st['idsz']['ids_small.txt.gz'])} bytes |
| `ids/ids_large.txt.gz` | the ids of the large size, one per line, sorted as strings | 1 | {n(nidl)} | {n(st['idsz']['ids_large.txt.gz'])} bytes |
| `ids/small_ids.tsv.gz` | tab-separated `id`, `rank_hash` of the small size | 1 | {n(nids)} | {n(st['idsz']['small_ids.tsv.gz'])} bytes |
| `ids/pool_ids.tsv.gz` | tab-separated `id`, `rank_hash`, `part` of the large size (`part` is the file name in `large/` without `.jsonl.gz`) | 1 | {n(nidl)} | {n(st['idsz']['pool_ids.tsv.gz'])} bytes |
| `SHA256SUMS` | sha256 of every file above, in `sha256sum` format | 1 | | |

The works in `small/` are also in `large/`: they are stored twice so that a user of the small size downloads {gb(st['small_gz'])} and not {gb(st['large_gz'])}. In both folders each work is one line, and the lines keep the order of the OpenAlex snapshot.

## Size of the records

Bytes of JSON per work, the line plus its newline, before compression.

| Size | Works | JSON bytes | Mean | Median | 99th percentile | Smallest | Largest |
|---|---:|---:|---:|---:|---:|---:|---:|
| small | {n(s['works'])} | {n(s['json_bytes'])} | {n(round(s['mean']))} | {n(s['median'])} | {n(s['p99'])} | {n(s['min'])} | {n(s['max'])} |
| large | {n(l['works'])} | {n(l['json_bytes'])} | {n(round(l['mean']))} | {n(l['median'])} | {n(l['p99'])} | {n(l['min'])} | {n(l['max'])} |

## How the works were selected

Source: the OpenAlex works snapshot, release 2026-10-14, `s3://openalex/data/jsonl/works/`: {n(st['snapshot_records'])} works in {n(st['large_files'])} files. The selection depends only on the work id, not on file order.

1. The **rank** of a work is the first 8 bytes of `SHA-256(seed + "|" + id)`, read as a big-endian unsigned 64-bit integer, where the seed is `{SEED}` and the id is the full `id` field of the record, as UTF-8. It is written below as 16 hex digits. For example, the work `{ex_id}` has rank `{ex_rank}`:

   ```python
   import hashlib
   h = hashlib.sha256(b"{SEED}|{ex_id}").digest()[:8]
   print(h.hex())  # {ex_rank}
   ```

2. The **pool** is every work whose rank, as an integer, is below `floor({st['large_pool_target']} * 2**64 / {st['snapshot_records']})` = `0x{thr}`. The pool is the **large** size: {n(l['works'])} works. Its highest rank is `{st['maxrank']}`.
3. The **small** size is the {n(s['works'])} works of the pool with the lowest ranks. The {n(s['works'])}th lowest rank is `{st['cut']}`, and the next rank is higher, so the cut is not a tie.

A lower threshold keeps a subset of what a higher one keeps, so the sizes are nested: small is a subset of large. All records are kept whole, with no field dropped or changed.

## Checks run before publishing

All of these passed on the files as published here:

- every file's sha256 equals the one recorded when the sample was made ({st['large_files']} files in `large/`, {st['small_files']} in `small/`, the four files in `ids/`);
- every line starts with a work id; the work counts and JSON bytes equal the counts recorded when the sample was made;
- every id and every rank is unique in `large/`;
- every rank recomputed from the id is below the pool threshold, and the recomputed ranks and parts equal `ids/small_ids.tsv.gz` and `ids/pool_ids.tsv.gz`;
- the works in `small/` are exactly the {n(s['works'])} lowest-rank works of `large/`;
- every line in `small/` equals the line of the same work in `large/`, byte for byte (compared by a hash of the line);
- `ids/ids_small.txt.gz` and `ids/ids_large.txt.gz` list exactly the ids in `small/` and `large/`.

## Verify a download

From the folder that holds `small/`, `large/`, `ids/` and `SHA256SUMS`:

```bash
sha256sum -c SHA256SUMS
```

Check only one size by filtering the list, for example `grep ' small/' SHA256SUMS | sha256sum -c`.

## Read the records

```bash
zcat small/{first_small} | head -n 1
```

```python
import gzip, json
with gzip.open("small/{first_small}", "rt") as f:
    work = json.loads(f.readline())
print(work["id"], work["type"])
```

## What the records are

The records are as OpenAlex published them. Fields that OpenAlex leaves null, empty or absent for a work are null, empty or absent here too (for example `language`, `abstract_inverted_index` and `ids.doi` are null or missing in many works). Nothing was cleaned, repaired or filled in, so a work can be incomplete, and OpenAlex's own errors are in the sample. This is a sample of the whole snapshot with no filter on type, language, year or quality.

## Reproduce

The sampling procedure, the benchmark that uses these files and the design notes are in [github.com/humemai/mmdbbench](https://github.com/humemai/mmdbbench): see [`docs/next-design.md`](https://github.com/humemai/mmdbbench/blob/main/docs/next-design.md) (section "Dataset: OpenAlex works") and [`docs/reproduce-next.md`](https://github.com/humemai/mmdbbench/blob/main/docs/reproduce-next.md). The selection rule above is complete: with the snapshot and the seed, the ranks give the same sample.

## Licence and attribution

OpenAlex data is released under [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/), and so are these files. Attribution is not required, and it is appreciated. Please cite OpenAlex:

> Priem, J., Piwowar, H., and Orr, R. (2022). OpenAlex: A fully-open index of scholarly works, authors, venues, institutions, and concepts. arXiv:2205.01833. https://arxiv.org/abs/2205.01833

This is a derived sample made by the MMDBBench project. It is not an official OpenAlex product, and OpenAlex did not review it.
"""
assert "\u2014" not in card
open(f"{ST}/README.md", "w").write(card)
print("card written", len(card))
