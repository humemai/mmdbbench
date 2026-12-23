"""OpenAlex works as tables for the table lanes: flatten, check, document, and the smoke.

  flatten --subset DIR --out DIR        the works of DIR (*.jsonl.gz) to one `<table>.jsonl.gz` per table and `manifest.json` (SHA-256 of every
                                        file, rows, mapping hash); then the equivalence check of the files against the JSON (exit 1 on a mismatch)
  check   --subset DIR --tables DIR     the same check on an existing output directory
  doc     [--check]                     write MAPPING.md from the mapping (with --check: fail if the committed file differs)
  smoke   --subset DIR [--work DIR]     flatten, load every table engine, run the equivalence check on each and every query once, print the table.
                                        Not a study: nothing is timed.

Run it with the engines' packages, e.g. (SQLite is the standard library; PostgreSQL needs Docker and the pinned image):
  nice -n 19 taskset -c 12-15 uv run --no-project --with duckdb==2.0.1 --with sqlean.py==3.54.1.0 --with arcadedb-jvm==26.12.1.post1 --with 'psycopg[binary]==3.3.11' \\
      python -I experiments/table_lanes/openalex/oa_cli.py smoke --subset <dir>
"""

import argparse
import json
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.dirname(HERE), os.path.dirname(os.path.dirname(HERE))):
    if p not in sys.path:
        sys.path.insert(0, p)

import oa_doc  # noqa: E402
import oa_queries as q  # noqa: E402
import oa_spec as spec  # noqa: E402

MAPPING_MD = os.path.join(HERE, "MAPPING.md")
FIXTURE = os.path.join(HERE, "fixtures")


def flatten(subset, out):
    files = spec.subset_files(subset)
    if not files:
        raise SystemExit(f"no *.jsonl.gz under {subset}")
    manifest = spec.write_tables(spec.read_works(files), out)
    manifest["subset_files"] = [os.path.relpath(f, subset) for f in files]
    with open(os.path.join(out, "manifest.json"), "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=1, sort_keys=True)
    return files, manifest


def check_files(files, out):
    """The build check on the output files: the works rebuilt from the table files against the published works."""
    src = spec.source_fingerprint(spec.read_works(files))
    its = spec.read_tables(out)
    counts = {t.name: 0 for t in spec.ordered_tables()}
    rows = {n: [] for n in ("works", "work_authorship_institutions", "work_topics")}
    derived = {n: list(its[n]) for n in spec.DERIVED}
    auth = []

    def tee(name):
        for r in its[name]:
            counts[name] += 1
            if name in rows:
                rows[name].append(r)
            if name == "work_authorships":
                auth.append((r[0], r[1], r[2 + [c for c, _ in spec.TABLES[name].columns[2:]].index("author_id")]))
            yield r

    cited_i = [c for c, _ in spec.TABLES["works"].columns].index("cited_by_count")
    cited = [0]

    def tee_works():
        for r in tee("works"):
            cited[0] += r[cited_i] or 0
            yield r

    iters = {t.name: (tee_works() if t.name == "works" else tee(t.name)) for t in spec.ordered_tables()}
    tab = spec.Fingerprint()
    for rec in spec.rebuild_stream(iters):
        tab.works.add(spec.canon_dumps(rec).encode("utf-8"))
    tab.counts, tab.cited = counts, cited[0]  # counted while the rebuild streamed the files
    for w, p, a in auth:
        tab.auth.add(json.dumps([w, p, a]).encode())
    summary = spec.compare(src, tab, "table files")
    bad = spec.verify_derived(rows, derived)
    if bad:
        raise spec.EquivalenceError(f"derived table(s) differ from their rule: {bad}")
    return summary


def engine_check(src, eng):
    """The equivalence check on an engine's tables: everything is read back from the engine (not from the files)."""
    counts = {t.name: eng.count(t.name) for t in spec.ordered_tables()}
    its = {t.name: eng.dump(t.name) for t in spec.ordered_tables()}
    tab = spec.table_fingerprint(its, counts, eng.cited_sum(), eng.authors())
    summary = spec.compare(src, tab, eng.name)
    bad = spec.verify_derived(
        {n: eng.dump(n) for n in ("works", "work_authorship_institutions", "work_topics")},
        {n: eng.dump(n) for n in spec.DERIVED},
    )
    if bad:
        raise spec.EquivalenceError(f"derived table(s) differ from their rule on {eng.name}: {bad}")
    return summary


def read_rows(out, tables):
    its = spec.read_tables(out)
    return {n: list(its[n]) for n in tables}


def smoke(subset, work, engines, cpus, mem_gb):
    work = work or tempfile.mkdtemp(prefix="oa-smoke-", dir=os.path.expanduser("~/build-scratch"))
    os.makedirs(work, exist_ok=True)
    tdir = os.path.join(work, "tables")
    t0 = time.time()
    files, manifest = flatten(subset, tdir)
    src = spec.source_fingerprint(spec.read_works(files))
    print(
        f"flattened {src.works.n} works into {len(spec.table_names())} tables, {sum(v['rows'] for v in manifest['tables'].values())} rows "
        f"in {time.time() - t0:.1f}s; derived copies that disagree: {manifest['derived_conflicts']}"
    )
    check_files(files, tdir)
    print("equivalence of the table files with the JSON: ok")
    p = q.Params(read_rows(tdir, ["works", "work_authorships", "work_topics"]))
    cells = {}  # (row, engine) -> text
    answers = {}  # (query id, engine) -> (status, answer)
    n_works = src.works.n
    import oa_engines

    failed = False
    for name in engines:
        eng = oa_engines.make(name, cpus, mem_gb)
        try:
            try:
                info = eng.load(tdir, os.path.join(work, "store"))
                cells[("load", name)] = f"ok ({eng.version()})"
            except Exception as e:  # noqa: BLE001
                cells[("load", name)] = (
                    "ERROR: " + str(e).strip().splitlines()[0][:70] if str(e).strip() else type(e).__name__
                )
                failed = True
                continue
            try:
                engine_check(src, eng)
                cells[("equivalence", name)] = "ok"
            except Exception as e:  # noqa: BLE001
                cells[("equivalence", name)] = "FAIL: " + str(e)[:90]
                failed = True
            for qid, lane, title, fn in q.QUERIES:
                try:
                    o = fn(eng, p)
                    answers[(qid, name)] = (o.status, o.answer, o.note)
                except Exception as e:  # noqa: BLE001
                    answers[(qid, name)] = ("error", None, (str(e).strip().splitlines() or [type(e).__name__])[0][:80])
            _ = info
        finally:
            eng.close()
    for qid, lane, title, fn in q.QUERIES:
        ref = None
        for pref in ("duckdb", "postgresql", *engines):
            a = answers.get((qid, pref))
            if a and a[0] == "ok":
                ref = a[1]
                break
        for name in engines:
            a = answers.get((qid, name))
            if a is None:
                cells[(qid, name)] = "-"
            elif a[0] == "cannot express":
                cells[(qid, name)] = "cannot express"
            elif a[0] == "error":
                cells[(qid, name)] = "ERROR: " + a[2]
                failed = True
            elif qid == "oltp_delete" and not (a[1] and a[1][0][0] == 0 and a[1][0][1] == n_works - 1) and a[1]:
                cells[(qid, name)] = "WRONG (rows left)"
                failed = True
            elif q.same(a[1], ref):
                cells[(qid, name)] = (
                    "ok" + (" (rewrite)" if a[2].startswith("rewrite") else "") + ("" if a[1] else " (empty)")
                )
            else:
                cells[(qid, name)] = "WRONG"
                failed = True
    rows = ["load", "equivalence"] + [x[0] for x in q.QUERIES]
    print()
    print("| row | " + " | ".join(engines) + " |")
    print("|---|" + "---|" * len(engines))
    for r in rows:
        print(f"| {r} | " + " | ".join(cells.get((r, e), "-") for e in engines) + " |")
    print()
    for (qid, name), a in sorted(answers.items()):
        if a[0] == "cannot express":
            print(f"{qid} on {name}: {a[2]}")
    return 1 if failed else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("flatten")
    a.add_argument("--subset", required=True)
    a.add_argument("--out", required=True)
    b = sub.add_parser("check")
    b.add_argument("--subset", required=True)
    b.add_argument("--tables", required=True)
    c = sub.add_parser("doc")
    c.add_argument("--check", action="store_true")
    d = sub.add_parser("smoke")
    d.add_argument("--subset", default=FIXTURE)
    d.add_argument("--work")
    d.add_argument("--engines", default=",".join(__import__("oa_engines").ENGINE_NAMES))
    d.add_argument("--cpus", default="12-15")
    d.add_argument("--mem-gb", type=int, default=4)
    args = ap.parse_args(argv)
    if args.cmd == "flatten":
        files, m = flatten(args.subset, args.out)
        try:
            s = check_files(files, args.out)
        except spec.EquivalenceError as e:
            print("EQUIVALENCE FAILED: " + str(e))
            return 1
        print(
            json.dumps(
                {
                    "works": s["works"],
                    "rows": sum(v["rows"] for v in m["tables"].values()),
                    "canonical_hash": s["canonical_hash"],
                }
            )
        )
        return 0
    if args.cmd == "check":
        try:
            s = check_files(spec.subset_files(args.subset), args.tables)
        except spec.EquivalenceError as e:
            print("EQUIVALENCE FAILED: " + str(e))
            return 1
        print("ok", s["works"], "works", s["canonical_hash"][:24])
        return 0
    if args.cmd == "doc":
        text = oa_doc.render()
        if args.check:
            ok = os.path.exists(MAPPING_MD) and open(MAPPING_MD, encoding="utf-8").read() == text
            print("MAPPING.md is current" if ok else "MAPPING.md differs from the mapping: run `oa_cli.py doc`")
            return 0 if ok else 1
        with open(MAPPING_MD, "w", encoding="utf-8") as fh:
            fh.write(text)
        print("wrote", MAPPING_MD)
        return 0
    return smoke(args.subset, args.work, args.engines.split(","), args.cpus, args.mem_gb)


if __name__ == "__main__":
    sys.exit(main())
