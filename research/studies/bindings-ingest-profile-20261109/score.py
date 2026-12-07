#!/usr/bin/env python3
"""REMOVE WHEN: the study (README.md in this folder) is scored and its verdict is folded into research/bindings-write-path-audit-20261109.md.
score.py: reads results/cells/*.json (profile.py), prints the phase tables (seconds and shares of the median over repetitions) and the verdict of the decision rule written in README.md BEFORE any run.
NO SPEED CLAIM: the tables say seconds per phase and shares; the verdict names which fix is worth an A/B, never a ratio to quote.
usage: python -I score.py --results DIR [--smoke]      |      python -I score.py --selftest"""
import argparse
import json
import os
import statistics
import sys
import tempfile

CATS = ("caller", "prep", "validate", "boundary", "commit", "rest")
LI_STR = ("l_returnflag", "l_linestatus", "l_shipdate", "l_shipmode")
LANE = {"li": "ic_par", "part": "im", "g1": "cv", "e2": "cv", "l3d": "cv"}
NOVAL = {"part": "im_noval", "g1": "cv_noval", "e2": "cv_noval", "l3d": "cv_noval"}
# thresholds of the decision rule (README.md, "Decision rule")
T_VALIDATE = 0.10     # R1: share of the lane wall that the validation costs
T_COLUMNAR = 0.75     # R2: sequential columnar wall at most this fraction of the parallel call's wall
T_STRING = 0.20       # R3: share of the JVM LineItem call spent converting the four string columns
T_STR_NUM = 1.5       # R3 corroboration: string-only wall over numeric-only wall
T_GLUE = 0.30         # R4: share of Python work in the wheel (prep + validate)
T_ENGINE = 0.70       # R4: share of foreign calls and commits
T_GC = 0.05           # R5: share of Python cyclic collections
MiB = 1024.0 * 1024.0


def med(xs):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else None


def spread(xs):
    xs = [x for x in xs if x is not None]
    if len(xs) < 2 or not statistics.median(xs):
        return 0.0
    return (max(xs) - min(xs)) / statistics.median(xs)


def f3(x):
    return "n/a" if x is None else f"{x:.3f}"


def pct(x):
    return "n/a" if x is None else f"{100.0 * x:5.1f}"


def read_cells(res):
    cells_dir = os.path.join(res, "cells")
    cells, void, failed = [], [], []
    started = set()
    for fn in sorted(os.listdir(cells_dir)) if os.path.isdir(cells_dir) else []:
        if fn.endswith(".wrap.txt"):
            started.add(fn[:-len(".wrap.txt")])
    for label in sorted(started):
        base = os.path.join(cells_dir, label)
        try:
            rc = open(base + ".wrap.txt").read().strip()
        except OSError:
            rc = "rc=?"
        if not os.path.exists(base + ".json"):
            failed.append((label, f"{rc}, no result file"))
            continue
        try:
            d = json.load(open(base + ".json"))
        except ValueError:
            failed.append((label, "unreadable result file"))
            continue
        d["label"] = label
        why = []
        if rc != "rc=0":
            why.append(rc)
        if d.get("cpus") != 4:
            why.append(f"cpus {d.get('cpus')} not 4")
        try:
            if open(base + ".foreign.txt").read().strip():
                why.append("foreign load on cores 8-11: " + open(base + ".foreign.txt").read().strip())
        except OSError:
            why.append("no foreign-load file")
        if not d.get("tree_ok"):
            why.append("wheel tree not the pinned one")
        if not d.get("ok"):
            why.append("in-process check failed: " + "; ".join(d.get("problems", [])[:2]))
        if why:
            void.append((label, "; ".join(why)))
        else:
            cells.append(d)
    return cells, void, failed


def cell_stats(d):
    wins = d["windows"]
    st = {"W": sum(w["wall"] for w in wins), "cat": {c: sum(w["cat"].get(c, 0.0) for w in wins) for c in CATS},
          "gc_s": sum(w.get("gc_s", 0.0) for w in wins), "gc_n": sum(w.get("gc_n", 0) for w in wins), "col": {}, "names": {}, "calls": {}, "n_win": len(wins)}
    for w in wins:
        for k, v in w.get("col", {}).items():
            st["col"][k] = st["col"].get(k, 0.0) + v
        for k, v in w.get("names", {}).items():
            st["names"][k] = st["names"].get(k, 0) + v
        for k, v in w.get("n", {}).items():
            st["calls"][k] = st["calls"].get(k, 0) + v
    st["rows"] = d["rows_per_call"] * d["calls"]
    b, e = d.get("cg_before"), wins[-1].get("cg") if wins else None
    st["anon"] = (e["anon"] - b["anon"]) if (b and e and "anon" in b and "anon" in e) else None
    st["file"] = (e["file"] - b["file"]) if (b and e and "file" in b and "file" in e) else None
    st["rss"] = wins[-1].get("rss_mib") if wins else None
    st["probe"] = d.get("probe")
    st["digest"] = d.get("digest")
    return st


def group(cells):
    g = {}
    for d in cells:
        g.setdefault((d["wheel"], d["shape"], d["variant"]), []).append(cell_stats(d))
    return g


def agg(stats):
    """Median over repetitions of the seconds per phase and of the shares."""
    W = [s["W"] for s in stats]
    out = {"n": len(stats), "W": med(W), "spread": spread(W), "rows": stats[0]["rows"]}
    for c in CATS:
        out[c] = med([s["cat"][c] for s in stats])
        out["sh_" + c] = med([s["cat"][c] / s["W"] if s["W"] else None for s in stats])
    out["gc_s"] = med([s["gc_s"] for s in stats])
    out["sh_gc"] = med([s["gc_s"] / s["W"] if s["W"] else None for s in stats])
    out["sh_py"] = med([(s["cat"]["prep"] + s["cat"]["validate"]) / s["W"] if s["W"] else None for s in stats])
    out["sh_eng"] = med([(s["cat"]["boundary"] + s["cat"]["commit"]) / s["W"] if s["W"] else None for s in stats])
    cols = {}
    for s in stats:
        for k, v in s["col"].items():
            cols.setdefault(k, []).append(v)
    out["col"] = {k: med(v) for k, v in cols.items()}
    out["sh_str"] = med([sum(v for k, v in s["col"].items() if k in LI_STR) / s["W"] if (s["W"] and s["col"]) else None for s in stats])
    names = {}
    for s in stats:
        for k, v in s["names"].items():
            names.setdefault(k, []).append(v)
    out["names"] = {k: med(v) for k, v in names.items()}
    wrapped = {}
    for s in stats:
        for k, v in s["calls"].items():
            wrapped.setdefault(k, []).append(v)
    out["calls"] = {k: med(v) for k, v in wrapped.items()}
    out["anon_b_row"] = med([s["anon"] / s["rows"] if (s["anon"] is not None and s["rows"]) else None for s in stats])
    out["anon_mib"] = med([s["anon"] / MiB if s["anon"] is not None else None for s in stats])
    out["file_mib"] = med([s["file"] / MiB if s["file"] is not None else None for s in stats])
    out["rss"] = med([s["rss"] for s in stats])
    pr = [s["probe"] for s in stats if s["probe"]]
    out["probe_json"] = med([p["json_s"] for p in pr])
    out["probe_tagged"] = med([p["tagged_s"] for p in pr])
    out["probe_rows"] = pr[0]["rows"] if pr else None
    return out


def digests_agree(cells):
    """Every cell that loads the same shape and the same column set must have stored the same thing; returns a list of problems."""
    seen, bad = {}, []
    for d in cells:
        dg = d.get("digest") or {}
        key = (d["shape"], tuple(dg.get("cols", [])))
        seen.setdefault(key, {}).setdefault(dg.get("text"), []).append(d["label"])
    for key, texts in seen.items():
        if len(texts) > 1:
            bad.append(f"{key[0]} {list(key[1])}: {len(texts)} different stored digests: " + " | ".join(f"{t}: {len(l)} cells" for t, l in texts.items()))
    return bad


def render(cells, void, failed, smoke):
    L = []
    P = L.append
    G = group(cells)
    A = {k: agg(v) for k, v in G.items()}
    P(f"cells ok {len(cells)}, void {len(void)}, failed {len(failed)}")
    P("PROFILE, UNTIMED, NO SPEED CLAIM. Seconds are the median over the repetitions of the summed measured windows of one cell; shares are of that wall.")
    P("")
    for label, why in void:
        P(f"VOID   {label}: {why}")
    for label, why in failed:
        P(f"FAILED {label}: {why}")
    bad = digests_agree(cells)
    for b in bad:
        P(f"DIGEST MISMATCH {b}")
    P("")
    P("== phases (seconds | share of the wall, percent) ==")
    P(f"{'wheel':6} {'shape':5} {'variant':9} {'reps':4} {'wall_s':>8} {'spread':>6} | " + " ".join(f"{c:>8}" for c in CATS) + " | " + " ".join(f"{c:>6}" for c in CATS) + f" | {'pygc_s':>7} {'py%':>5} {'eng%':>5}")
    for k in sorted(A, key=lambda k: (k[1], k[0], k[2])):
        a = A[k]
        P(f"{k[0]:6} {k[1]:5} {k[2]:9} {a['n']:4d} {f3(a['W']):>8} {a['spread']:6.2f} | " + " ".join(f"{f3(a[c]):>8}" for c in CATS) + " | " + " ".join(f"{pct(a['sh_' + c]):>6}" for c in CATS)
          + f" | {f3(a['gc_s']):>7} {pct(a['sh_py']):>5} {pct(a['sh_eng']):>5}")
    P("py% = (prep + validate) / wall: Python work inside the wheel that a bindings change can reach. eng% = (boundary + commit) / wall: foreign calls and commits, which include the engine's own work. caller is the lane's own row building; rest is unwrapped Python and, on the JVM parallel paths, the wait for the writers.")
    P("")
    P("== memory (cgroup files inside the cell: anon and file growth from before the warm measured load to after the last window; RSS at the end) ==")
    P(f"{'wheel':6} {'shape':5} {'variant':9} {'anon_MiB':>9} {'B/row':>8} {'file_MiB':>9} {'rss_MiB':>8}")
    for k in sorted(A, key=lambda k: (k[1], k[0], k[2])):
        a = A[k]
        P(f"{k[0]:6} {k[1]:5} {k[2]:9} {f3(a['anon_mib']):>9} {f3(a['anon_b_row']):>8} {f3(a['file_mib']):>9} {f3(a['rss']):>8}")
    P("")
    P("== foreign calls per cell (median count over the measured windows; names are the native entries or the JVM batcher methods) ==")
    for k in sorted(A, key=lambda k: (k[1], k[0], k[2])):
        P(f"{k[0]:6} {k[1]:5} {k[2]:9} " + ", ".join(f"{n}={v:g}" for n, v in sorted(A[k]["names"].items())))
    P("")
    P("== JVM LineItem: seconds converting each column (core._column_to_java), median over repetitions ==")
    for k in sorted(A):
        if k[0] == "jvm" and k[1] == "li" and A[k]["col"]:
            P(f"{k[2]:9} " + ", ".join(f"{c}={f3(v)}" for c, v in sorted(A[k]['col'].items())) + f" | strings share {pct(A[k]['sh_str'])}%")
    P("")
    P("== validation probe (outside every window: the same scalar rows through json.dumps and through json_bulk_dumps_tagged, median of the repetitions) ==")
    P(f"{'wheel':6} {'shape':5} {'variant':9} {'rows':>6} {'json_s':>8} {'tagged_s':>9} {'excess_s':>9}")
    for k in sorted(A, key=lambda k: (k[1], k[0], k[2])):
        a = A[k]
        if a["probe_rows"]:
            P(f"{k[0]:6} {k[1]:5} {k[2]:9} {a['probe_rows']:6d} {f3(a['probe_json']):>8} {f3(a['probe_tagged']):>9} {f3(a['probe_tagged'] - a['probe_json']):>9}")
    P("")
    P("== VERDICT (the decision rule of README.md, written before any run; each line is a statement about which fix is worth an A/B, not a speed claim) ==")
    inval = bool(bad)
    if inval:
        P("INVALID: variants of one shape stored different data; no verdict below stands.")
    # R1: #318
    r1, r1_lines = False, []
    for shape in ("part", "g1", "e2", "l3d"):
        for wheel in ("jvm", "native"):
            lane, nov = A.get((wheel, shape, LANE[shape])), A.get((wheel, shape, NOVAL[shape]))
            if lane is None:
                r1_lines.append(f"  {wheel} {shape}: lane cell missing")
                continue
            if nov is not None:
                drop = (lane["W"] - nov["W"]) / lane["W"] if lane["W"] else 0.0
                holds = drop >= T_VALIDATE and drop > lane["spread"]
                r1_lines.append(f"  {wheel} {shape}: wall without validation is {pct(drop)} percent below the lane wall (spread of the lane reps {lane['spread']:.2f}); validate share {pct(lane['sh_validate'])} percent: {'HOLDS' if holds else 'no'}")
            else:
                holds = (lane["sh_validate"] or 0.0) >= T_VALIDATE
                r1_lines.append(f"  {wheel} {shape}: validate share {pct(lane['sh_validate'])} percent, json_bulk_dumps_tagged calls " + str(sum(v for k, v in lane["calls"].items() if "json_bulk_dumps_tagged" in k)) + f": {'HOLDS' if holds else 'no (the loop is not on this path or is small)'}")
            r1 = r1 or holds
    for wheel in ("native", "jvm"):
        for v in ("im_seq", "im_par"):
            a = A.get((wheel, "li", v))
            if a:
                r1_lines.append(f"  {wheel} li {v}: validate share {pct(a['sh_validate'])} percent (information, not a rule input)")
    P(f"#318 (validation loop before json.dumps): {'WORTH AN A/B' if (r1 and not inval) else 'NOT WORTH AN A/B on the measured shapes' if not inval else 'UNDECIDED'}" + ("" if r1 else " (R1 holds for no shape)"))
    for line in r1_lines:
        P(line)
    # R2: #325
    ip, isq = A.get(("native", "li", "ic_par")), A.get(("native", "li", "ic_seq"))
    if ip and isq:
        ratio = isq["W"] / ip["W"] if ip["W"] else None
        drop = 1.0 - ratio if ratio is not None else 0.0
        r2 = ratio is not None and ratio <= T_COLUMNAR and drop > ip["spread"]
        P(f"#325 (native insert_columns(parallel=True) skips the columnar entry): {'WORTH AN A/B' if (r2 and not inval) else 'NOT WORTH AN A/B' if not inval else 'UNDECIDED'}")
        P(f"  native li: sequential columnar wall is {pct(ratio)} percent of the parallel call's wall (rule: at most {100 * T_COLUMNAR:.0f} and the drop above the spread {ip['spread']:.2f}); ic_par: py {pct(ip['sh_py'])} percent, caller {pct(ip['sh_caller'])} percent, engine side {pct(ip['sh_eng'])} percent")
        for v in ("im_seq", "im_par"):
            a = A.get(("native", "li", v))
            if a:
                P(f"  native li {v}: wall is {pct(a['W'] / ip['W'] if ip['W'] else None)} percent of ic_par's (insert_many on the same rows, information)")
        if ("native", "li", "ic_seq") in A:
            P("  ic_seq entry used: " + ", ".join(f"{n}={v:g}" for n, v in sorted(isq["names"].items()) if "insert" in n))
    else:
        P("#325: UNDECIDED (native li ic_par or ic_seq cells missing)")
    # R3: #324
    jp, jn, js = A.get(("jvm", "li", "ic_par")), A.get(("jvm", "li", "ic_num")), A.get(("jvm", "li", "ic_str"))
    if jp:
        r3 = (jp["sh_str"] or 0.0) >= T_STRING
        P(f"#324 (JVM string columns cross JPype one element at a time): {'WORTH AN A/B' if (r3 and not inval) else 'NOT WORTH AN A/B' if not inval else 'UNDECIDED'}")
        line = f"  jvm li ic_par: the four string columns take {pct(jp['sh_str'])} percent of the wall (rule: at least {100 * T_STRING:.0f}); prep {pct(jp['sh_prep'])} percent, boundary {pct(jp['sh_boundary'])} percent, rest {pct(jp['sh_rest'])} percent"
        if jn and js and jn["W"]:
            line += f"; string-only wall is {js['W'] / jn['W']:.2f} times the numeric-only wall (corroboration: at least {T_STR_NUM})"
        P(line)
    else:
        P("#324: UNDECIDED (jvm li ic_par cell missing)")
    # R4/R5: glue against engine, per shape, information for the issues and for the owner
    P("Glue against engine per lane cell (R4: py% at least 30 means a bindings change can reach a main share; eng% at least 70 means the foreign calls and commits dominate; R5: Python GC at least 5 percent):")
    for shape in ("li", "part", "g1", "e2", "l3d"):
        for wheel in ("native", "jvm"):
            a = A.get((wheel, shape, LANE[shape]))
            if not a:
                continue
            tags = []
            if (a["sh_py"] or 0) >= T_GLUE:
                tags.append("PYTHON-GLUE-HEAVY")
            if (a["sh_eng"] or 0) >= T_ENGINE:
                tags.append("ENGINE-SIDE-DOMINANT")
            if (a["sh_caller"] or 0) >= T_GLUE:
                tags.append("LANE-ROW-BUILDING-HEAVY (not reachable by the bindings)")
            if (a["sh_gc"] or 0) >= T_GC:
                tags.append("PYTHON-GC")
            P(f"  {wheel:6} {shape:5} py {pct(a['sh_py'])} caller {pct(a['sh_caller'])} eng {pct(a['sh_eng'])} rest {pct(a['sh_rest'])} gc {pct(a['sh_gc'])}: " + (", ".join(tags) or "no rule holds"))
    return "\n".join(L) + "\n"


def mk_cell(res, wheel, shape, variant, rep, wall, shares, col=None, probe=None, text="n=10", rc="rc=0", cpus=4, foreign="", ok=True, names=None, rows=1000, calls=4):
    cells = os.path.join(res, "cells")
    os.makedirs(cells, exist_ok=True)
    label = f"{wheel}-{shape}-{variant}-r{rep}"
    cat = {c: wall * shares.get(c, 0.0) for c in CATS}
    cat["rest"] = wall - sum(v for c, v in cat.items() if c != "rest")
    wins = [{"kind": "call", "label": "call0", "wall": wall, "cat": cat, "n": {}, "names": names or {"x": 1}, "col": col or {}, "gc_n": 0, "gc_s": 0.0,
             "cg": {"current": 3 * 2 ** 20, "anon": 3 * 2 ** 20, "file": 0}, "rss_mib": 100.0}]
    d = {"wheel": wheel, "shape": shape, "variant": variant, "rep": rep, "cpus": cpus, "tree_ok": True, "ok": ok, "problems": [] if ok else ["synthetic failure"],
         "rows_per_call": rows, "calls": calls, "windows": wins, "cg_before": {"current": 0, "anon": 0, "file": 0}, "probe": probe,
         "digest": {"ok": True, "text": text, "cols": ["a"], "bad": [], "table": "T"}}
    with open(os.path.join(cells, label + ".json"), "w") as f:
        json.dump(d, f)
    with open(os.path.join(cells, label + ".wrap.txt"), "w") as f:
        f.write(rc + "\n")
    with open(os.path.join(cells, label + ".foreign.txt"), "w") as f:
        f.write(foreign)


def selftest():
    with tempfile.TemporaryDirectory() as td:
        # a world where all three issues are worth an A/B
        for rep in (1, 2, 3):
            j = 0.01 * rep
            mk_cell(td, "native", "li", "ic_par", rep, 10.0 + j, {"prep": 0.5, "boundary": 0.3})
            mk_cell(td, "native", "li", "ic_seq", rep, 4.0 + j, {"prep": 0.05, "boundary": 0.85})
            mk_cell(td, "native", "li", "im_par", rep, 10.5, {"prep": 0.5, "boundary": 0.3})
            mk_cell(td, "jvm", "li", "ic_par", rep, 5.0 + j, {"prep": 0.35, "boundary": 0.55}, col={"l_shipdate": 1.0, "l_shipmode": 0.5, "l_orderkey": 0.01})
            mk_cell(td, "jvm", "li", "ic_num", rep, 1.0, {"prep": 0.02, "boundary": 0.9})
            mk_cell(td, "jvm", "li", "ic_str", rep, 4.0, {"prep": 0.4, "boundary": 0.5})
            mk_cell(td, "jvm", "part", "im", rep, 8.0 + j, {"validate": 0.25, "prep": 0.05, "boundary": 0.6}, probe={"rows": 100, "json_s": 0.01, "tagged_s": 0.03})
            mk_cell(td, "jvm", "part", "im_noval", rep, 6.0, {"prep": 0.05, "boundary": 0.8})
            mk_cell(td, "native", "part", "im", rep, 3.0, {"prep": 0.2, "boundary": 0.7})
        cells, void, failed = read_cells(td)
        assert len(cells) == 27 and not void and not failed, (len(cells), void, failed)
        out = render(cells, void, failed, False)
        assert "#318 (validation loop before json.dumps): WORTH AN A/B" in out, out
        assert "#325 (native insert_columns(parallel=True) skips the columnar entry): WORTH AN A/B" in out, out
        assert "#324 (JVM string columns cross JPype one element at a time): WORTH AN A/B" in out, out
        assert "jvm part: wall without validation is" in out and "percent below the lane wall" in out and "HOLDS" in out, out
        assert "cells ok 27, void 0, failed 0" in out
        print(out)
    with tempfile.TemporaryDirectory() as td:
        # a world where none holds, plus a void cell of each kind and a failed cell
        for rep in (1, 2, 3):
            mk_cell(td, "native", "li", "ic_par", rep, 10.0, {"prep": 0.1, "boundary": 0.8})
            mk_cell(td, "native", "li", "ic_seq", rep, 9.5, {"prep": 0.1, "boundary": 0.8})
            mk_cell(td, "jvm", "li", "ic_par", rep, 5.0, {"prep": 0.05, "boundary": 0.9}, col={"l_shipdate": 0.05})
            mk_cell(td, "jvm", "part", "im", rep, 8.0, {"validate": 0.02, "boundary": 0.9})
            mk_cell(td, "jvm", "part", "im_noval", rep, 7.9, {"boundary": 0.9})
        mk_cell(td, "jvm", "li", "ic_str", 1, 4.0, {"prep": 0.4}, cpus=2)
        mk_cell(td, "jvm", "li", "ic_num", 1, 4.0, {"prep": 0.4}, foreign="busy")
        mk_cell(td, "jvm", "g1", "cv", 1, 4.0, {"prep": 0.4}, ok=False)
        mk_cell(td, "jvm", "g1", "cv_noval", 1, 4.0, {"prep": 0.4}, rc="rc=3")
        os.makedirs(os.path.join(td, "cells"), exist_ok=True)
        with open(os.path.join(td, "cells", "native-e2-cv-r1.wrap.txt"), "w") as f:
            f.write("rc=1\n")
        cells, void, failed = read_cells(td)
        assert len(cells) == 15 and len(void) == 4 and len(failed) == 1, (len(cells), len(void), len(failed))
        out = render(cells, void, failed, False)
        assert "#318 (validation loop before json.dumps): NOT WORTH AN A/B" in out, out
        assert "#325 (native insert_columns(parallel=True) skips the columnar entry): NOT WORTH AN A/B" in out, out
        assert "#324 (JVM string columns cross JPype one element at a time): NOT WORTH AN A/B" in out, out
        assert out.count("VOID ") == 4 and "FAILED native-e2-cv-r1" in out, out
    with tempfile.TemporaryDirectory() as td:
        # variants of one shape that stored different data: the verdict is INVALID
        for rep in (1, 2, 3):
            mk_cell(td, "native", "li", "ic_par", rep, 10.0, {"prep": 0.5}, text="n=10")
            mk_cell(td, "native", "li", "ic_seq", rep, 4.0, {"prep": 0.05}, text="n=11")
        cells, void, failed = read_cells(td)
        out = render(cells, void, failed, False)
        assert "DIGEST MISMATCH" in out and "INVALID" in out and "#325 (native insert_columns(parallel=True) skips the columnar entry): UNDECIDED" in out, out
    print("selftest ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results")
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        selftest()
        return
    if not args.results:
        sys.exit("score.py: --results DIR or --selftest")
    cells, void, failed = read_cells(args.results)
    sys.stdout.write(render(cells, void, failed, args.smoke))
    if failed:
        sys.exit(2)


main()
