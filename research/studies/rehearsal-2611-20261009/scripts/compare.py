"""Compare rehearsal rows: candidate vs laptop 26.10.1 reference vs mini 26.10.1 rows.
usage: compare.py cand.jsonl ref.jsonl mini.jsonl
"""
import json, sys, re, collections

def load(p):
    out = []
    try:
        for l in open(p):
            l = l.strip()
            if l:
                out.append(json.loads(l))
    except FileNotFoundError:
        pass
    return out

def key(r):
    return (r.get("lane"), r.get("scale"), r.get("workload"), r.get("backend"),
            r.get("durability_class") or "relaxed", str(r.get("gav", "")))

cand, ref, mini = (load(p) for p in sys.argv[1:4])
C = {key(r): r for r in cand}
R = {key(r): r for r in ref}
M = collections.defaultdict(list)
for r in mini:
    M[key(r)[:5]].append(r)

TIME = re.compile(r"(_elapsed_s$|_p50_ms|_median_ms|_ms_p50|^build_s$|_build_s$|^ingest.*_s$|_wall_s$|^index_s$|_open_ms$|_s_median$)")
flags = []
print("== per-cell status ==")
for k in sorted(set(C) | set(R), key=str):
    c, r = C.get(k), R.get(k)
    st = []
    for tag, x in (("cand", c), ("ref", r)):
        if x is None:
            st.append(f"{tag}=MISSING")
        else:
            err = x.get("error")
            bad = x.get("rc") not in (0, None) or x.get("oom_killed") or err
            cens = [q for q in x if q.endswith("_censored") and x[q]]
            st.append(f"{tag}=rc{x.get('rc')}{' OOM' if x.get('oom_killed') else ''}{' CENSORED:' + ','.join(cens) if cens else ''}")
            if bad or cens:
                flags.append((k, tag, "error/oom/censored", (str(err) or "")[-400:], cens))
    print(k, " ".join(st))
    if not (c and r):
        continue
    # answers
    for d in sorted(q for q in set(c) | set(r) if q.startswith("res_") and q.endswith("_digest")):
        if c.get(d) != r.get(d):
            q = d[4:-7]
            flags.append((k, "digest", d, f"cand={c.get(d)} n={c.get('res_'+q+'_n')} sample={str(c.get('res_'+q+'_sample'))[:160]} | ref={r.get(d)} n={r.get('res_'+q+'_n')} sample={str(r.get('res_'+q+'_sample'))[:160]}", None))
    # other answer-like fields
    for f in sorted(set(c) | set(r)):
        if re.search(r"(recall|_count$|_rows$|^n_|_n$|_ok$|lost|violat|mismatch)", f) and not f.startswith("res_") and "warmup" not in f and "iters" not in f:
            if isinstance(c.get(f), (int, float, str, bool)) and c.get(f) != r.get(f):
                cv, rv = c.get(f), r.get(f)
                if isinstance(cv, float) and isinstance(rv, float) and abs(cv - rv) <= 0.002 * max(abs(rv), 1e-9):
                    continue
                flags.append((k, "field", f, f"cand={cv} ref={rv}", None))
    # timing
    for f in sorted(set(c) & set(r)):
        if not TIME.search(f) or f.startswith("warm_"):
            continue
        cv, rv = c.get(f), r.get(f)
        if not isinstance(cv, (int, float)) or not isinstance(rv, (int, float)) or rv <= 0:
            continue
        floor = 0.5 if f.endswith("_ms") else 0.5  # ignore tiny values (noise)
        if rv < floor and cv < floor:
            continue
        ratio = cv / rv
        if ratio > 1.5:
            flags.append((k, "slow", f, f"cand={cv} ref={rv} x{ratio:.2f}", None))
    # memory
    for f in ("peak_anon_mib_sum", "peak_mib_sum"):
        if isinstance(c.get(f), (int, float)) and isinstance(r.get(f), (int, float)) and r[f] > 0:
            if c[f] / r[f] > 1.25:
                flags.append((k, "mem", f, f"cand={c[f]} ref={r[f]} x{c[f]/r[f]:.2f}", None))

print("\n== laptop ref vs mini 26.10.1 digests (same tier) ==")
for k, r in sorted(R.items(), key=lambda kv: str(kv[0])):
    ms = M.get(k[:5]) or []
    if not ms:
        continue
    m = ms[0]
    diffs = [d for d in r if d.startswith("res_") and d.endswith("_digest") and d in m and r[d] != m[d]]
    print(k[:5], "mini rows", len(ms), "digest diffs vs mini:", diffs or "none")

print("\n== memory (peak_anon_mib_sum; cap) ==")
for k in sorted(set(C) & set(R), key=str):
    c, r = C[k], R[k]
    print(k[:4], "cand", c.get("peak_anon_mib_sum"), "ref", r.get("peak_anon_mib_sum"), "cap", c.get("mem_cap"), "heap", c.get("heap"))

print("\n== FLAGS ==")
for f in flags:
    print(f)
