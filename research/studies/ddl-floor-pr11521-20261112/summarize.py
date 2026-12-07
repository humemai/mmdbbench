"""Tables of the PR 11521 pre-verification, every number from the raw files (nothing typed).

  summarize.py ddl RAW      DdlFloor output (run.sh) -> markdown: timings with spread, strace flush counts per statement, pass rule
  summarize.py crash RAW    crash_probe.py output (crash_probe.sh) -> markdown: kills, reopen results, copy states, pass rule
  summarize.py smoke DIR    the checks of smoke.sh; exit 1 on the first failure

Run as: uv run --no-project --python 3.12 python -I summarize.py MODE DIR
"""
import glob
import json
import os
import re
import statistics
import sys
from collections import Counter, defaultdict

ARMS = ["base", "head"]
JDKS = ["jdk25", "jdk21"]
WARM = 1          # round 0 is the first database a JVM creates: left out of the timings
RULE_TEXT = """Pass rule (fixed before any run, README.md):
 1. per schema write after the first of an open, the schema-file flushes (fsync of schema.prev.json + schema.json + the directory) are 2 on the head and 3 on the base, in every strace run (both JDKs);
 2. on the head the first schema write of a REOPENED database flushes the copy as before (3), the writes after it 2;
 3. every kill of the crash probe on the head ends in a complete reopen (open ok, CHECK DATABASE without error, completed statements present, no fallback to schema.prev.json): 100 percent, and the same for the base;
 4. after a simulated power failure of the copy (emptied, zero-filled, cut in half, deleted) the head rebuilds a whole schema.prev.json at the reopen (100 percent);
 5. timings are reported with their spread (median, and min to max over the JVMs, per JVM pair head/base), never compared by eye."""


def med(v):
    return statistics.median(v) if v else float("nan")


def f(x, nd=1):
    return "n/a" if x != x else f"{x:.{nd}f}"


def mm(v, nd=1):
    return "n/a" if not v else f"{f(med(v), nd)} ({f(min(v), nd)} to {f(max(v), nd)})"


# ------------------------------------------------------------------ ddl
def parse_out(path):
    """-> rows: STMT (variant, r, i, ms, writes), EVT (variant, r, name, ms), BATCH (variant, r, ms), MARK (name, micros)"""
    stmt, evt, batch, marks, errs = [], [], [], [], []
    for line in open(path, encoding="utf-8", errors="replace"):
        p = line.rstrip("\n").split("\t")
        if p[0] == "STMT" and len(p) >= 9:
            stmt.append((p[3], int(p[4]), int(p[5]), float(p[7]), int(p[8])))
        elif p[0] == "EVT" and len(p) >= 7:
            evt.append((p[3], int(p[4]), p[5], float(p[6])))
        elif p[0] == "BATCH" and len(p) >= 7:
            batch.append((p[3], int(p[4]), float(p[5]), int(p[6])))
        elif p[0] == "MARK" and len(p) >= 5:
            marks.append((p[3], int(p[4])))
        elif p[0] == "ERR":
            errs.append(p[3:])
    return stmt, evt, batch, marks, errs


FS_RE = re.compile(r"^(\d+)\s+(\d+\.\d+)\s+(fsync|fdatasync)\(\d+<([^>]*)>")
RN_RE = re.compile(r"^(\d+)\s+(\d+\.\d+)\s+(rename|renameat|renameat2)\(.*\"([^\"]*)\"[^\"]*\)\s+=")


def classify_fsync(path):
    b = os.path.basename(path.rstrip("/"))
    if b.startswith("schema.prev.json"):
        return "copy"
    if b.startswith("schema.json"):
        return "primary"
    if re.match(r"^[a-z]+_\d+$", b):
        return "dir"
    return "other"


def strace_counts(strace_path, out_path):
    """-> {(variant, r, i): Counter} from the strace -ttt lines joined to the MARK wall-clock lines of the same run."""
    _, _, _, marks, _ = parse_out(out_path)
    ev = []
    for line in open(strace_path, encoding="utf-8", errors="replace"):
        m = FS_RE.match(line)
        if m:
            ev.append((float(m.group(2)), "fsync:" + classify_fsync(m.group(4))))
            continue
        m = RN_RE.match(line)
        if m:
            b = os.path.basename(m.group(4))
            ev.append((float(m.group(2)), "rename:" + ("copy" if b == "schema.prev.json" else "primary" if b == "schema.json" else "other")))
    ev.sort()
    ids = {}
    for name, us in marks:
        m = re.match(r"^(\w+)-(\d+)-(\d+|end)$", name)
        if m:
            ids[(m.group(1), int(m.group(2)), m.group(3))] = us / 1e6
    out = {}
    for (variant, r, idx), t0 in ids.items():
        if idx == "end":
            continue
        i = int(idx)
        t1 = ids.get((variant, r, str(i + 1)), ids.get((variant, r, "end")))
        if t1 is None:
            continue
        c = Counter(k for t, k in ev if t0 <= t < t1)
        out[(variant, r, i)] = c
    return out


def flush_total(c):
    return c["fsync:copy"] + c["fsync:primary"] + c["fsync:dir"]


def ddl(raw):
    L = []
    data = defaultdict(lambda: defaultdict(list))   # (arm, jdk) -> jvm -> parsed
    errs = []
    for path in sorted(glob.glob(os.path.join(raw, "*-jdk*-jvm*.out"))):
        base = os.path.basename(path)
        if base.startswith("strace"):
            continue
        m = re.match(r"^(head|base)-(jdk\d+)-jvm(\d+)\.out$", base)
        if not m:
            continue
        stmt, evt, batch, _, e = parse_out(path)
        data[(m.group(1), m.group(2))][int(m.group(3))] = (stmt, evt, batch)
        errs += [(base, x) for x in e]
    L.append("# DDL floor, PR 11521 head vs merge base\n")
    L.append(RULE_TEXT + "\n")
    L.append("Timed runs per arm and JDK: " + ", ".join(f"{a}-{j}: {len(data[(a, j)])}" for j in JDKS for a in ARMS) + f". ERR lines: {len(errs)}\n")
    env = os.path.join(raw, "env.txt")
    if os.path.exists(env):
        L.append("Arms (env.txt):\n```\n" + "".join(x for x in open(env) if x.startswith("arm ")) + "```\n")

    # per-statement time of the ten statements, one by one (perstmt and reopen variants), steady rounds only
    for variant in ("perstmt", "reopen"):
        L.append(f"## Time per statement, variant `{variant}` (ms; median over the JVM medians, min to max over the JVMs)\n")
        L.append("| JDK | arm | all 10 statements | first statement of the round | statements 2 to 10 | JVMs | ratio head/base per JVM pair (median, min to max) |\n|---|---|---|---|---|---|---|")
        for j in JDKS:
            per = {}
            for a in ARMS:
                allm, firstm, restm = {}, {}, {}
                for k, (stmt, _, _) in data[(a, j)].items():
                    rows = [(i, ms) for (v, r, i, ms, w) in stmt if v == variant and r >= WARM]
                    if rows:
                        allm[k] = med([ms for _, ms in rows])
                        firstm[k] = med([ms for i, ms in rows if i == 0])
                        restm[k] = med([ms for i, ms in rows if i > 0])
                per[a] = (allm, firstm, restm)
            for a in ARMS:
                allm, firstm, restm = per[a]
                if a == "head" and per["base"][0]:
                    ks = sorted(set(allm) & set(per["base"][0]))
                    ratios = [allm[k] / per["base"][0][k] for k in ks if per["base"][0][k] > 0]
                    rt = f"{f(med(ratios), 2)} ({f(min(ratios), 2)} to {f(max(ratios), 2)}), n={len(ratios)}" if ratios else "n/a"
                else:
                    rt = ""
                L.append(f"| {j} | {a} | {mm(list(allm.values()))} | {mm(list(firstm.values()))} | {mm(list(restm.values()))} | {len(allm)} | {rt} |")
        L.append("")

    # schema writes per statement (the harness reads schemaVersion), batched variants, close and reopen
    L.append("## Schema writes per statement and the other events\n")
    L.append("| JDK | arm | schema writes per statement (set of values) | `script` ms | `bulk` ms | `tx` ms | `close` ms | `reopen` ms | `first_insert` ms |\n|---|---|---|---|---|---|---|---|---|")
    for j in JDKS:
        for a in ARMS:
            ws, bt, ev = Counter(), defaultdict(list), defaultdict(list)
            for k, (stmt, evt, batch) in data[(a, j)].items():
                ws.update(w for (v, r, i, ms, w) in stmt if v in ("perstmt", "reopen"))
                for v, r, ms, w in batch:
                    if r >= WARM:
                        bt[v].append(ms)
                for v, r, name, ms in evt:
                    if r >= WARM and v == "perstmt":
                        ev[name].append(ms)
            L.append(f"| {j} | {a} | {dict(ws)} | {mm(bt['script'])} | {mm(bt['bulk'])} | {mm(bt['tx'])} | {mm(ev['close'])} | {mm(ev['reopen'])} | {mm(ev['first_insert'])} |")
    L.append("")

    # strace: flushes per statement
    L.append("## Flushes per statement (strace -f -y -ttt, joined to the statements by time)\n")
    L.append("`schema flushes` = fsync of schema.prev.json (copy) + schema.json (primary) + the database directory; `other fsync` = every other file; `renames` = rename of the two schema files.\n")
    L.append("| JDK | arm | variant | statements | schema flushes (set of values) | copy / primary / dir fsync of the modal statement | other fsync (set) | renames copy / primary (modal) |\n|---|---|---|---|---|---|---|---|")
    verdict = []
    for j in JDKS:
        for a in ARMS:
            sp, op = os.path.join(raw, f"strace-{a}-{j}.txt"), os.path.join(raw, f"strace-{a}-{j}.out")
            if not (os.path.exists(sp) and os.path.exists(op)):
                L.append(f"| {j} | {a} | missing | | | | | |")
                verdict.append((j, a, False, "no strace run"))
                continue
            cnt = strace_counts(sp, op)
            ok_all = True
            reasons = []
            for variant in ("perstmt", "reopen"):
                sel = {k: c for k, c in cnt.items() if k[0] == variant}
                if not sel:
                    L.append(f"| {j} | {a} | {variant} | 0 | | | | |")
                    ok_all = False
                    reasons.append(f"{variant}: no statements joined")
                    continue
                late = [c for (v, r, i), c in sel.items() if i >= 1]
                first = [c for (v, r, i), c in sel.items() if i == 0]
                # the first statement of an open: `reopen` = the first write of a reopened database; for `perstmt` the create() is the open
                for label, rows in (("stmt 1 of the round", first), ("stmts 2 to 10", late)):
                    if not rows:
                        continue
                    tot = sorted(Counter(flush_total(c) for c in rows).items())
                    modal = Counter((c["fsync:copy"], c["fsync:primary"], c["fsync:dir"]) for c in rows).most_common(1)[0][0]
                    oth = sorted(set(c["fsync:other"] for c in rows))
                    rn = Counter((c["rename:copy"], c["rename:primary"]) for c in rows).most_common(1)[0][0]
                    L.append(f"| {j} | {a} | {variant}, {label} | {len(rows)} | {dict(tot)} | {modal[0]} / {modal[1]} / {modal[2]} | {oth} | {rn[0]} / {rn[1]} |")
                want_late = 2 if a == "head" else 3
                if any(flush_total(c) != want_late for c in late):
                    ok_all = False
                    reasons.append(f"{variant}: a later statement did not have {want_late} flushes")
                if variant == "reopen" and first and a == "head" and any(flush_total(c) != 3 for c in first):
                    ok_all = False
                    reasons.append("reopen: the first write after the open did not flush the copy (3)")
                if variant == "reopen" and first and a == "base" and any(flush_total(c) != 3 for c in first):
                    ok_all = False
                    reasons.append("reopen base: first write not 3")
            verdict.append((j, a, ok_all, "; ".join(reasons)))
    L.append("")
    L.append("## Flush rule (1 and 2 of the pass rule)\n")
    for j, a, ok, why in verdict:
        L.append(f"- {a} {j}: {'PASS' if ok else 'FAIL'} {why}")
    L.append("")
    return "\n".join(L)


# ------------------------------------------------------------------ crash
def load_crash(raw):
    recs = defaultdict(list)
    for path in sorted(glob.glob(os.path.join(raw, "*-jdk*.jsonl"))):
        for line in open(path):
            if line.strip():
                r = json.loads(line)
                recs[(r["arm"], "jdk" + r["jdk"])].append(r)
    return recs


def prev_state(r, key):
    d = r.get(key)
    return d["prev"] if d else "none"


def crash(raw):
    recs = load_crash(raw)
    L = ["# Crash probe, PR 11521 head vs merge base\n", RULE_TEXT + "\n"]
    L.append("A kill -9 leaves the page cache intact, so a process kill alone cannot tear a file; the `-pl` modes damage schema.prev.json of a copy of the killed database (length 0, zeros, half, deleted) before the reopen, which is the state a power failure can leave an unflushed copy in.\n")
    L.append("`complete` = open ok, completed statements present (schemaVersion and signature), CHECK DATABASE without an error field, no fallback to schema.prev.json.\n")
    L.append("## Reopen after the kill\n")
    L.append("| JDK | arm | mode | runs | killed | complete | not complete | copy after the kill (whole/empty/torn/missing) | copy after reopen | copy after clean close |\n|---|---|---|---|---|---|---|---|---|---|")
    bad = []
    verdicts = []
    for j in JDKS:
        for a in ARMS:
            rs = recs.get((a, j), [])
            if not rs:
                L.append(f"| {j} | {a} | no data | | | | | | | |")
                verdicts.append((j, a, False, "no data"))
                continue
            ok = True
            why = []
            for mode in ("control", "fsyncK", "barrier", "close", "barrier-pl", "close-pl"):
                sel = [r for r in rs if r["mode"] == mode]
                if not sel:
                    continue
                kill = sum(1 for r in sel if r.get("killed"))
                comp = sum(1 for r in sel if r.get("complete"))
                before = Counter(prev_state(r, "files_before") for r in sel)
                after = Counter(prev_state(r, "files_after_open") for r in sel)
                closed = Counter(prev_state(r, "files_after_close") for r in sel)
                L.append(f"| {j} | {a} | {mode} | {len(sel)} | {kill} | {comp} | {len(sel) - comp} | {dict(before)} | {dict(after)} | {dict(closed)} |")
                if comp != len(sel):
                    ok = False
                    why.append(f"{mode}: {len(sel) - comp} not complete")
                    bad += [(j, a, mode, r.get("K"), r.get("phase"), r.get("open_fail"), r.get("sv_ok"), r.get("sig_ok"), r.get("check_error"),
                             r.get("fell_back"), r.get("mutate")) for r in sel if not r.get("complete")][:5]
                if mode.endswith("-pl") and a == "head":
                    if any(prev_state(r, "files_after_open") != "whole" for r in sel):
                        ok = False
                        why.append(f"{mode}: the copy was not rebuilt whole at the reopen")
            verdicts.append((j, a, ok, "; ".join(why)))
    L.append("")
    L.append("## Where the fsyncK kills landed (phase of the last line the burst printed) and which file's flush it was\n")
    L.append("| JDK | arm | phase | kills | complete | kill target of the last fsync (counts) |\n|---|---|---|---|---|---|")
    for j in JDKS:
        for a in ARMS:
            sel = [r for r in recs.get((a, j), []) if r["mode"] == "fsyncK"]
            ph = defaultdict(list)
            for r in sel:
                ph[re.sub(r"\d+$", "N", r["phase"]) if r["phase"].startswith(("in-stmt", "after-stmt")) else r["phase"]].append(r)
            for name, rows in sorted(ph.items()):
                tg = Counter(re.sub(r"\.\d+\.tmp$|\d+$", "", str(r.get("kill_target"))) for r in rows)
                L.append(f"| {j} | {a} | {name} | {sum(1 for r in rows if r.get('killed'))} of {len(rows)} | {sum(1 for r in rows if r.get('complete'))} | {dict(tg)} |")
    L.append("")
    L.append("## Open of a big schema (ms; median, min to max)\n")
    L.append("| JDK | arm | schema.json bytes | open after clean close | open after kill -9 (recovery) | runs | rebuilt-copy warning in the crash opens |\n|---|---|---|---|---|---|---|")
    for j in JDKS:
        for a in ARMS:
            rs = recs.get((a, j), [])
            cl = [r["open_ms"] for r in rs if r["mode"] == "bigopen-clean" and r.get("open_ms") is not None]
            cr = [r["open_ms"] for r in rs if r["mode"] == "bigopen-crash" and r.get("open_ms") is not None]
            sz = [r["schema_bytes"] for r in rs if r["mode"].startswith("bigopen")]
            rb = sum(1 for r in rs if r["mode"] == "bigopen-crash" and r.get("log_rebuilt"))
            L.append(f"| {j} | {a} | {sz[0] if sz else 'n/a'} | {mm(cl)} | {mm(cr)} | {len(cl)} / {len(cr)} | {rb} |")
    L.append("")
    L.append("## Crash rule (3 and 4 of the pass rule)\n")
    for j, a, ok, why in verdicts:
        L.append(f"- {a} {j}: {'PASS' if ok else 'FAIL'} {why}")
    if bad:
        L.append("\nFirst failing runs (jdk, arm, mode, K, phase, open_fail, sv_ok, sig_ok, check_error, fell_back, mutate):\n```")
        L += [str(b) for b in bad[:12]]
        L.append("```")
    L.append("")
    return "\n".join(L)


# ------------------------------------------------------------------ smoke
def fail(msg):
    print("SMOKE FAIL:", msg, file=sys.stderr)
    sys.exit(1)


def smoke(d):
    out = os.path.join(d, "strace-head-jdk25.out")
    sp = os.path.join(d, "strace-head-jdk25.txt")
    if not (os.path.exists(out) and os.path.exists(sp)):
        fail("no strace run")
    marks = parse_out(out)[3]
    if len(marks) < 22:  # 2 variants (perstmt, reopen) x (10 statements + the end mark)
        fail(f"only {len(marks)} MARK lines in the strace run (need 22)")
    cnt = strace_counts(sp, out)
    sel = [c for (v, r, i), c in cnt.items() if v == "perstmt" and i >= 1]
    if not sel or all(flush_total(c) == 0 for c in sel):
        fail("the strace join found no schema flush in any statement (time join broken)")
    print("strace join: statements joined", len(cnt), "schema flushes of perstmt statements 2-10:", sorted(Counter(flush_total(c) for c in sel).items()))
    for a, j in (("head", "25"), ("base", "25"), ("head", "21")):
        p = os.path.join(d, "crash", f"{a}-jdk{j}.jsonl")
        if not os.path.exists(p):
            fail(f"no crash results for {a} jdk{j}")
        rs = [json.loads(x) for x in open(p) if x.strip()]
        modes = Counter(r["mode"] for r in rs)
        for need in ("identity", "control", "calibration", "fsyncK", "barrier", "barrier-pl", "close", "close-pl", "bigopen-clean", "bigopen-crash"):
            if modes[need] == 0:
                fail(f"{a} jdk{j}: no {need} record ({dict(modes)})")
        ctl = [r for r in rs if r["mode"] == "control"][0]
        if not ctl.get("complete"):
            fail(f"{a} jdk{j}: control not complete: {ctl}")
        if any(r.get("open_ms") is None for r in rs if r["mode"].startswith("bigopen")):
            fail(f"{a} jdk{j}: a big open gave no time")
        ks = [r for r in rs if r["mode"] == "fsyncK"]
        print(f"{a} jdk{j}: modes {dict(modes)}; fsyncK killed {sum(1 for r in ks if r.get('killed'))} of {len(ks)}; phases {dict(Counter(r['phase'] for r in ks))}")
    print("smoke checks passed")


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("ddl", "crash", "smoke"):
        print(__doc__)
        sys.exit(2)
    mode, path = sys.argv[1], sys.argv[2]
    if mode == "ddl":
        print(ddl(path))
    elif mode == "crash":
        print(crash(path))
    else:
        smoke(path)
