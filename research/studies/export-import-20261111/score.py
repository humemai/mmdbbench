"""score.py OUT [OUT ...] [--reps N] : applies the pre-registered rules R1..R16 of README.md to OUT/rows.jsonl and OUT/digests/*.json.

Prints one line per finding, `KIND RULE CELL TEXT`, KIND in PASS / FAIL / INVALID / INCOMPLETE / INFO, and one last `VERDICT` line:
FAIL if any FAIL, else INVALID if any INVALID, else INCOMPLETE if any INCOMPLETE, else PASS. Differences are always `k of N` records (never a
percentage); a PASS says `0 of N`. A cell is (wheel, size, shape, variant). Stdlib only. No number is typed in the README: it is copied from this output.
"""
import gzip
import json
import os
import statistics
import sys
from collections import defaultdict

PIN_WHEEL = "26.11.1.post2"
KINDS = ["PASS", "FAIL", "INVALID", "INCOMPLETE", "INFO"]
cnt = defaultdict(int)


def say(kind, rule, cell, text):
    cnt[kind] += 1
    print("%s %s %s %s" % (kind, rule, cell, text))


def cell_name(r):
    return "%s/%d/%s/%s" % (r["wheel"], r["size"], r["shape"], r["variant"])


def med(xs):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else None


def f(x, nd=3):
    return "n/a" if x is None else ("%.*f" % (nd, x))


def load_json(path):
    try:
        with open(path) as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def read_recs(path):
    d = {}
    try:
        with gzip.open(path, "rt") as fh:
            for line in fh:
                t, k, p, h = line.rstrip("\n").split("\t")
                d[(t, k, p)] = h
    except OSError:
        return None
    return d


def compare(ref, oth, ref_recs, oth_recs):
    """-> list of (what, k, N, examples). k None = unknown."""
    out = []
    for t, n in sorted(ref["counts"].items()):
        m = oth["counts"].get(t, 0)
        if m != n:
            out.append(("%s count" % t, abs(n - m), n, ["%d vs %d records" % (m, n)]))
    for t in sorted(oth["counts"]):
        if t not in ref["counts"]:
            out.append(("%s count" % t, oth["counts"][t], 0, ["type not in the reference"]))
    for key, va in sorted(ref["props"].items()):
        vb = oth["props"].get(key)
        t = key.split(".")[0]
        if vb == va:
            continue
        k, ex = None, []
        if ref_recs is not None and oth_recs is not None:
            bad = sorted({kk[1] for kk, h in ref_recs.items() if kk[0] == t and kk[2] == key.split(".", 1)[1] and oth_recs.get(kk) != h}, key=str)
            k, ex = len(bad), bad[:5]
        out.append((key, k, ref["counts"].get(t, 0), ex if vb is not None else ["property missing"]))
    for key in sorted(oth["props"]):
        if key not in ref["props"]:
            out.append((key, None, 0, ["property not in the reference"]))
    return out


def schema_diff(a, b):
    out = []
    for t, sa in sorted((a or {}).items()):
        if t == "__error__":
            continue
        sb = (b or {}).get(t)
        if sb is None:
            out.append("%s: type missing" % t)
            continue
        for part in ("props", "indexes"):
            if sa.get(part) != sb.get(part):
                out.append("%s %s: %s vs %s" % (t, part, json.dumps(sa.get(part))[:150], json.dumps(sb.get(part))[:150]))
    return out


def fmt_diffs(diffs):
    return "; ".join("%s: %s of %d%s" % (w, "?" if k is None else k, n, (" e.g. " + ",".join(map(str, ex))) if ex else "") for w, k, n, ex in diffs)


def main():
    outs = [a for a in sys.argv[1:] if not a.startswith("--")]
    reps_wanted = 3
    if "--reps" in sys.argv:
        reps_wanted = int(sys.argv[sys.argv.index("--reps") + 1])
        outs = [o for o in outs if o != str(reps_wanted)]
    rows = []
    for o in outs:
        p = os.path.join(o, "rows.jsonl")
        if not os.path.exists(p):
            say("INVALID", "R14", o, "no rows.jsonl")
            continue
        with open(p) as fh:
            for line in fh:
                if line.strip():
                    r = json.loads(line)
                    r["_out"] = o
                    rows.append(r)
    for r in rows:
        if r["phase"] == "probe" and "case" not in r and not r.get("ok"):
            say("INVALID", "R14", "%s/probe" % r["wheel"], "the probe phase failed (%s): %s" % (r.get("where"), str(r.get("error"))[:200]))
    probes = [r for r in rows if r["phase"] == "probe" and "case" in r]
    for r in rows:
        if r["phase"] == "expect":
            say("INFO", "R9", "gen/%d/%s/%s" % (r["size"], r["shape"], r["variant"]), "pure row generation (no engine) generate_s=%s: subtract it from the load wall to compare the load with import" % f(r.get("generate_s")))
    rows = [r for r in rows if r["phase"] not in ("probe", "expect")]

    # R15 identity
    ident = defaultdict(set)
    for r in rows + probes:
        if r.get("ok") is not None and "wheel_version" in r:
            ident[r["wheel"]].add((r["wheel_version"], r.get("engine_version"), r.get("jdk"), r.get("backend_ok")))
    for w, s in sorted(ident.items()):
        for v, e, j, b in sorted(s, key=str):
            say("INFO", "R15", w, "wheel_version=%s engine_version=%s jdk=%s backend_ok=%s" % (v, e, j, b))
        if len(s) != 1 or any(v != PIN_WHEEL or b is not True for v, _e, _j, b in s):
            say("INVALID", "R15", w, "rows disagree on identity or are not wheel %s on the right backend" % PIN_WHEEL)

    # group rows
    cells = defaultdict(lambda: defaultdict(dict))
    for r in rows:
        key = r["phase"] + (":" + r["which"] if r["phase"] == "digest" else "") + (":" + r["api"] if r["phase"] == "export" else "") + (":" + r["kind"] if r["phase"] == "mutate" else "")
        cells[cell_name(r)][r["rep"]][key] = r

    def dig(r, which, rep):
        row = cells[r][rep].get("digest:" + which)
        if not row or not row.get("ok"):
            return None, None
        d = load_json(os.path.join(row["_out"], "digests", "%s-%s.json" % ("%s-%d-%s-%s-r%d" % (row["wheel"], row["size"], row["shape"], row["variant"], rep), which)))
        recs = None
        if d and d.get("recs"):
            recs = read_recs(os.path.join(row["_out"], "digests", d["recs"]))
        return d, recs

    for c in sorted(cells):
        reps = cells[c]
        done = 0
        src_digests = []
        for rep in sorted(reps):
            ph = reps[rep]
            cl = "%s rep=%d" % (c, rep)
            any_row = next(iter(ph.values()))
            main = "Doc" if any_row["shape"] == "doc" else "Item"
            # R14: a harness error is not a result
            for k, r in sorted(ph.items()):
                if not r.get("ok") and r.get("where") == "harness":
                    say("INVALID", "R14", cl, "phase %s failed in the harness (not a result): %s" % (k, str(r.get("error"))[:200]))
            for k in ["gen", "digest:src", "export:sql", "export:py", "import", "digest:imp", "backup", "restore", "digest:rst"]:
                if k not in ph and not (k == "export:py" and "export:sql" not in ph):
                    if k in ("import", "digest:imp", "export:py") and ph.get("export:sql", {}).get("ok") is False:
                        continue
                    if k in ("restore", "digest:rst") and ph.get("backup", {}).get("ok") is False:
                        continue
                    say("INCOMPLETE", "R14", cl, "no row for phase %s" % k)
            gen = ph.get("gen")
            src, src_recs = dig(c, "src", rep)
            exp_path = os.path.join(any_row["_out"], "digests", "exp-%d-%s-%s.json" % (any_row["size"], any_row["shape"], any_row["variant"]))
            exp = load_json(exp_path)
            exp_recs = read_recs(os.path.join(any_row["_out"], "digests", exp["recs"])) if exp and exp.get("recs") else None
            # R5 load fidelity (a finding about the loader, never part of the round-trip verdict)
            if gen and not gen.get("ok"):
                say("FAIL", "R5", cl, "load failed (%s): %s" % (gen.get("where"), str(gen.get("error"))[:200]))
                continue
            if src and exp:
                d = compare(exp, src, exp_recs, src_recs)
                if d:
                    say("FAIL", "R5", cl, "LOAD differs from the generator (loader finding, not export/import): " + fmt_diffs(d))
                else:
                    say("PASS", "R5", cl, "0 of %d records differ between the generator and the source database in any property (counts %s)" % (sum(src["counts"].values()), json.dumps(src["counts"])))
            if src:
                src_digests.append(json.dumps([src["counts"], src["props"]], sort_keys=True))
            # R1..R3 round trip, R6 backup + restore
            ok_cmp = 0
            for label, which, prow in (("export+import", "imp", ph.get("import")), ("backup+restore", "rst", ph.get("restore"))):
                rule = "R1-R3" if which == "imp" else "R6"
                if src is None:
                    say("INCOMPLETE", rule, cl, "%s: no source digest to compare with" % label)
                    continue
                total = sum(src["counts"].values())
                if which == "imp" and ph.get("export:sql") and not ph["export:sql"].get("ok"):
                    say("FAIL", rule, cl, "EXPORT failed (%s): %s; %d of %d records exported" % (ph["export:sql"].get("where"), str(ph["export:sql"].get("error"))[:220], 0, total))
                    continue
                oth, oth_recs = dig(c, which, rep)
                if prow is not None and not prow.get("ok"):
                    inn = ", ".join("%s %d of %d" % (t, (oth or {"counts": {}})["counts"].get(t, 0), n) for t, n in sorted(src["counts"].items()))
                    say("FAIL", rule, cl, "%s FAILED (%s): %s; present afterwards: %s" % (label, prow.get("where"), str(prow.get("error"))[:260], inn))
                    continue
                if oth is None:
                    say("INCOMPLETE", rule, cl, "%s: no digest of the %s database" % (label, which))
                    continue
                d = compare(src, oth, src_recs, oth_recs)
                sd = schema_diff(src.get("schema"), oth.get("schema"))
                if d:
                    say("FAIL", rule, cl, "%s content/count differences per type.property: %s" % (label, fmt_diffs(d)))
                else:
                    say("PASS", rule, cl, "%s: 0 of %d records differ (counts %s, %d properties digested)" % (label, total, json.dumps(oth["counts"]), len(oth["props"])))
                if which == "imp":
                    if sd:
                        say("FAIL", "R3", cl, "schema differs after import: " + " | ".join(sd))
                    else:
                        say("PASS", "R3", cl, "types, property names and declared types, and index definitions equal after import")
                ok_cmp += 1 if (not d and (not sd or which != "imp")) else 0
            done += 1 if ok_cmp == 2 else 0
            # R7 negative controls (rep 1 only)
            for kind in ("prop", "cnt"):
                m = ph.get("mutate:" + kind)
                if m is None:
                    continue
                oth, oth_recs = dig(c, "src_" + kind, rep)
                if not m.get("ok") or src is None or oth is None:
                    say("INCOMPLETE", "R7", cl, "negative control %s did not run (%s)" % (kind, str(m.get("error"))[:120]))
                    continue
                d = compare(src, oth, src_recs, oth_recs)
                want = main + ".p_long" if kind == "prop" else ("Doc count" if main == "Doc" else "Link count")
                caught = [x for x in d if x[0] == want and x[1] == 1]
                if caught:
                    say("PASS", "R7", cl, "negative control '%s' (%s) CAUGHT: %s" % (kind, m.get("mutation"), fmt_diffs(d)))
                else:
                    say("FAIL", "R7", cl, "negative control '%s' (%s) NOT CAUGHT as exactly 1 difference in %s; found: %s. THE CHECK IS NOT TRUSTED: every PASS above is void" % (kind, m.get("mutation"), want, fmt_diffs(d) or "nothing"))
                    say("INVALID", "R7", cl, "negative control failed")
        # R8 determinism and repetitions
        if len(set(src_digests)) > 1:
            say("FAIL", "R8", c, "the source databases of different reps differ: the load is not deterministic")
        if len(reps) < reps_wanted:
            say("INCOMPLETE", "R8", c, "%d of %d repetitions present" % (len(reps), reps_wanted))
        else:
            say("INFO", "R8", c, "%d repetitions present, %d with every comparison equal" % (len(reps), done))

    # R16 probes
    for r in sorted(probes, key=lambda r: (r["wheel"], r["case"])):
        cl = "%s/probe/%s" % (r["wheel"], r["case"])
        if r.get("ok"):
            say("PASS", "R16", cl, "%s round trip exact (%s)" % (r["ptype"], r.get("src")))
        else:
            say("FAIL", "R16", cl, "%s failed at %s: %s (src=%s imp=%s)" % (r["ptype"], r.get("stage"), r.get("error", "values differ"), r.get("src"), r.get("imp")))

    # R9 to R13 figures (INFO only)
    fig = defaultdict(list)
    for c in cells:
        for rep, ph in cells[c].items():
            for k in ("gen", "export:sql", "export:py", "import", "backup", "restore"):
                if k in ph and ph[k].get("ok"):
                    fig[(c, k)].append(ph[k])
    meds = {}
    for (c, k), rs in sorted(fig.items()):
        w = [r["wall_s"] for r in rs]
        rec = rs[0]["records"]
        meds[(c, k)] = med(w)
        say("INFO", "R9/R10", c, "phase=%s n=%d wall_s median=%s min=%s max=%s s_per_1M_records=%s | peak VmHWM_mib=%s (baseline after open %s, phase %s) rss_end_mib=%s" % (
            k, len(rs), f(med(w)), f(min(w)), f(max(w)), f(med(w) / rec * 1e6 if rec else None, 1), f(med([r["hwm_mib"] for r in rs]), 1), f(med([r["hwm_open_mib"] for r in rs]), 1),
            rs[0]["hwm_phase"], f(med([r["rss_mib"] for r in rs]), 1)))
        if k in ("export:sql", "export:py"):
            say("INFO", "R11", c, "phase=%s file_bytes=%s plain_bytes=%s plain/compressed=%s file_bytes_per_record=%s" % (
                k, f(med([r["file_bytes"] for r in rs]), 0), f(med([r["plain_bytes"] for r in rs]), 0), f(med([r["plain_bytes"] / max(1, r["file_bytes"]) for r in rs]), 2), f(med([r["file_bytes"] for r in rs]) / rec if rec else None, 1)))
        if k in ("gen", "import", "restore"):
            say("INFO", "R11", c, "phase=%s db_bytes=%s" % (k, f(med([r["db_bytes"] for r in rs]), 0)))
        if k == "backup":
            say("INFO", "R11", c, "phase=backup zip_bytes=%s backup_dir_in_force=%s path=%s" % (f(med([r["file_bytes"] for r in rs]), 0), rs[0].get("backup_dir_in_force"), rs[0].get("backup_path")))
    for c in sorted({c for c, _k in meds}):
        g, e, i, b, s = (meds.get((c, k)) for k in ("gen", "export:sql", "import", "backup", "restore"))
        if g and e is not None and i is not None:
            say("INFO", "R12", c, "import/load=%s (export+import)/load=%s" % (f(i / g, 2), f((e + i) / g, 2)))
        if e is not None and i is not None and b is not None and s is not None:
            say("INFO", "R12", c, "(export+import)/(backup+restore)=%s" % f((e + i) / (b + s), 2))
    for (c, k), v in sorted(meds.items()):
        w, rest = c.split("/", 1)
        if w == "jvm" and ("native/" + rest, k) in meds and meds[("native/" + rest, k)]:
            say("INFO", "R13", c, "phase=%s jvm/native median wall ratio=%s (the wheels are never pooled)" % (k, f(v / meds[("native/" + rest, k)], 2)))

    if not rows or cnt["PASS"] == 0:  # 2026-11-11: with no OUT directory the scorer used to print PASS (0 findings); an empty run must never pass
        say("INCOMPLETE", "R14", ",".join(outs) or "-", "nothing was scored (no rows, or no passing rule): pass the OUT directories of a run")
    verdict = "FAIL" if cnt["FAIL"] else "INVALID" if cnt["INVALID"] else "INCOMPLETE" if cnt["INCOMPLETE"] else "PASS"
    print("VERDICT export-import-20261111 %s: %s (%s)" % (",".join(outs), verdict, ", ".join("%s=%d" % (k, cnt[k]) for k in KINDS)))
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
