#!/usr/bin/env python3
# REMOVE WHEN: see run.sh. compare.py OUTDIR [section]: store = wire-written vs embedded reference (stored class and value); errs = failed writes; read = what each protocol returns for a stored value.
import json, sys, collections
d = sys.argv[1]; sec = sys.argv[2] if len(sys.argv) > 2 else "store"
L = lambda f: [json.loads(l) for l in open(f"{d}/{f}")]
ref = {(r["type"], r["k"]): r["props"] for r in L("dump-ref.jsonl")}
wire = {(r["type"], r["k"], r["path"]): r["props"] for r in L("dump-wire.jsonl")}
ev = L("wire.jsonl")
if sec == "errs":
    for e in ev:
        if e["op"] == "write" and e["err"]: print(e["type"], e["k"], e["path"], "|", e["err"][:170].replace("\n", " "))
if sec == "store":
    wr = {(e["type"], e["k"], e["path"]): e["err"] for e in ev if e["op"] == "write"}
    for (t, k, p), err in wr.items():
        if err: continue
        r = ref.get((t, k)); w = wire.get((t, k, p))
        if w is None: print(f"{t} {k} {p}: MISSING in wire db"); continue
        for prop in ("v", "u"):
            a = (r or {}).get(prop); b = w.get(prop)
            if a != b: print(f"{t:15} {k:12} {p:13} {prop}: ref={a} | wire={b}")
if sec == "read":
    # protocol view of ref-db records and wire-db records
    proto = sys.argv[3]; db = sys.argv[4]
    for e in ev:
        if e["op"] == "read" and e["proto"] == proto and e["db"] == db:
            if "err" in e and "k" not in e: print(e["type"], "ERR", e["err"][:200]); continue
            s = (ref.get((e["type"], e["k"])) if db == "ref" else wire.get((e["type"], e["k"], e["path"]))) or {}
            print(f"{e['type']:15} {e['k']:12} {e['path']:13} stored={s.get('v')} | v={json.dumps(e['v'], ensure_ascii=False)} | u={json.dumps(e['u'], ensure_ascii=False)}"[:420])
