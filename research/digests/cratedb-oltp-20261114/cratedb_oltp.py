#!/usr/bin/env python3
"""CrateDB documents OLTP rerun (2026-11-14): stage generator, static check, mini check, install, row check, verify. stdlib only (python 3.8+).

PREPARED, NOT INSTALLED, NOT RUN. Nothing here writes to the mini except `install --apply` (new files under ~/stages-2611c/crateoltp/).

What it makes: six stages derived from the LIVE comparator stages of the CrateDB documents cells (qC28/qC31 pass 1, qC36/qC39 pass 2,
qC44/qC47 pass 3: same pins, image digests, wheel, gates and run_cell machinery as the comparators ran), with these edits (every
anchor counted once on the real bytes): the predecessor wait becomes a go-file guard, the harness is a pinned worktree (no git pull),
REPS=3, an own rep-state and an own rows file, the `olap` run_cell line is REPLACED by the `oltp` and `oltp strict` lines (so no analytics
cell runs again), and a row check before `finished`. Caps are the other engines' caps for the same cells, asserted.

Modes: gen-only | gen | static | check | install [--apply] | verify | plan | count (used inside the stages).
Environment: HARNESS_SHA (40 hex, no default: gen, static of a real gen, check, install and verify refuse without it), CRATEOLTP_STAGES
(live stage dir, default ~/stages-2611c), CRATEOLTP_WT (default ~/crateoltp-wt), CRATEOLTP_LIVE_REPO, CRATEOLTP_GEN.
"""
import difflib
import hashlib
import json
import os
import re
import statistics
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
HOME = os.path.expanduser("~")
PIN9 = "e85469273"
SHA40 = "e854692736b48971f92dff78a1e727bc570bb6a2"
BASE = "4272386cfa"   # the comparators' harness commit (HEAD of the live checkout), main at the time of the comparator pass
CRATE_IMAGE = "crate@sha256:e7bded344df487e2595f59d7edaa0cf96979a00ba51f12ee66d7fcf8cd65f5f4"
WHEEL_SHA = "d42bf5c40a3342e4f35a1c8041cb670cc7d8678beb16d50562321a80236d2225"
ALLOWED_DIFF = {"benchmarks/experiments/l1_tpc.py", "benchmarks/experiments/runner.py", "benchmarks/experiments/COMPARATORS.md",
                "benchmarks/experiments/test_cratedb_oltp.py"}
REPS_DEFAULT = 3
SIZES = {   # caps: the other engines' run_cell caps for the same cell (live qC03 lines 365-366 and qC05 lines 367-368, read 2026-11-14)
    "tpch1": {"sf": "1", "caps": {"relaxed": 1800, "strict": 2809}, "src": {1: "qC28", 2: "qC36", 3: "qC44"}, "cap_src": "qC03"},
    "tpch10": {"sf": "10", "caps": {"relaxed": 7200, "strict": 7200}, "src": {1: "qC31", 2: "qC39", 3: "qC47"}, "cap_src": "qC05"},
}
SRC_SHA = {   # sha256 of the six live stage files as read on the mini on 2026-11-14 (a regenerated stage is a different input: stop)
    "qC28": "523c20285d7b630344dff16d5c9d586ba7db991068f4dd9175b91b622edfefb5",
    "qC31": "9cc241a8d22a59edb5b967d72b711b9a2dacd7529118edd344d17a87f689cdae",
    "qC36": "0c7f3174f0a8f842bcfbd6a89a2d1553a2f47c8ed0f76e006b546b8e682f2e17",
    "qC39": "806facec56c13d03b8279d83c7855001d4f764343a5f9793288f2d8d66c34f82",
    "qC44": "1730b1a3d518ab5ec7e7f7a5fabaac76945ba60eb1662694c83dbdae8ccf452d",
    "qC47": "30eb9c11e83e0cb993111542eef8779cec5bf8d6c743c2a53fd3033c38f9e9c0",
}
OLD_TITLE = "documents analytics, CrateDB (no multi-statement transaction, so no OLTP table)"
NEW_TITLE = "CrateDB documents OLTP, single-record operations rerun (analytics rows stay)"
RF_NAME = "runs_page_%s_2611_crateoltp.jsonl" % PIN9
REPSTATE_NAME = "rep-state-2026-11-%s-crateoltp.tsv" % PIN9
TXN_DIGESTS = ("neworder", "stock", "payment", "payments")
DUMMY = "0" * 40


def die(msg):
    sys.exit("cratedb_oltp: " + msg)


def label(scale, strict):
    return "l1tpc/%s/cratedb_tpc/oltp%s" % (scale, " strict" if strict else "")


def new_id(p, scale):
    return "qOC%d%d" % (p, 1 if scale == "tpch1" else 2)


def run_id(scale, strict, rep):
    return "l1tpc_cratedb_tpc_oltp_%s_r%d%s" % (scale, rep, "_dstrict" if strict else "")


def plan(reps=REPS_DEFAULT):
    """Rep-major: rep 1 of both sizes first (the canary), then rep 2, then rep 3."""
    return [(p, sc, SIZES[sc]["src"][p], new_id(p, sc), [label(sc, False), label(sc, True)]) for p in range(1, reps + 1) for sc in SIZES]


def once(t, anchor, new, what):
    n = t.count(anchor)
    if n != 1:
        die("anchor for %s found %dx, expected 1: %r" % (what, n, anchor[:90]))
    return t.replace(anchor, new)


def patch(t, p, scale, sha, reps):
    old, nid, cfg = SIZES[scale]["src"][p], new_id(p, scale), SIZES[scale]
    if re.findall(r"^PASS=(\d+) ", t, re.M) != [str(p)]:
        die("%s is not pass %d" % (old, p))
    for what, s in (("engine pin", "SHA=%s\n" % SHA40), ("instrument", "export BENCH_INSTRUMENT=2026-11\n"),
                    ("cpuset", "export BENCH_CPUSET=0-11 BENCH_GRAPH_SOURCE=ldbc\n"), ("backends", 'BACKENDS="cratedb_tpc"\n'),
                    ("rep gate", 'rep_gate() {  # <label>: true when this pass may run the cell; says why when it may not\n')):
        once(t, s, s, what)
    if t.count(CRATE_IMAGE) < 2 or t.count(WHEEL_SHA) != 1:
        die("%s does not carry the comparator image digest and the pinned wheel sha256 this tool was written for" % old)
    if re.search(r"^[ \t]*CENSORED_AT\[", t, re.M):
        die("a CENSORED_AT seed line exists in the source: the rerun must not inherit a censoring")
    loop = re.compile(r'^for BE in \$BACKENDS; do\n  run_cell "l1tpc/%s/\$BE/olap" %s (\d+) "\$BE" olap "BENCH_TPC_SF=%s"\ndone\n' % (scale, scale, cfg["sf"]), re.M)
    if len(loop.findall(t)) != 1:
        die("the analytics run_cell loop of %s was not found exactly once" % old)
    wait_re = re.compile(r'^while ! grep -qx "[^"]+ ALL-DONE" "\$S" 2>/dev/null; do sleep 300; done\nsay "\$ID: [^\n]* finished, taking the machine"\n', re.M)
    if len(wait_re.findall(t)) != 1:
        die("the predecessor wait of %s was not found exactly once" % old)
    t = wait_re.sub(lambda _m: ('[ -e "$HOME/CRATEOLTP.go" ] || { say "$ID NOSTART: no $HOME/CRATEOLTP.go (the go for the CrateDB OLTP rerun)"; exit 0; }\n'
                                'say "$ID: CrateDB OLTP rerun stage, run by run_crateoltp.sh"\n'), t, count=1)
    t = once(t, "# %s. " % old, "# %s. " % nid, "header id")
    if t.count(OLD_TITLE) < 2:
        die("the stage title was not found in the header and the START line")
    t = t.replace(OLD_TITLE, NEW_TITLE)
    t = once(t, "ID=%s\n" % old, "ID=%s\nexec < /dev/null   # the driver gives every stage its own stdin\n" % nid, "ID")
    t = once(t, "REPO=$HOME/repos/humemai/arcadedb-embedded-python\n",
             "REPO=${CRATEOLTP_WT:-$HOME/crateoltp-wt}   # a dedicated worktree at RERUN_SHA, never the live checkout (no git pull)\n"
             "LIVE_REPO=$HOME/repos/humemai/arcadedb-embedded-python   # read only: its dist/ holds the pinned wheel (gitignored)\n"
             "RERUN_SHA=%s\n" % sha, "REPO")
    t = once(t, 'cd "$REPO" && git pull -q --ff-only || { say "$ID ABORT: pull"; exit 1; }\n',
             'cd "$REPO" || { say "$ID ABORT: no worktree $REPO"; exit 1; }\n'
             '[ "$(git -C "$REPO" rev-parse HEAD 2>/dev/null)" = "$RERUN_SHA" ] || { say "$ID ABORT: $REPO is not at RERUN_SHA $RERUN_SHA (no pull)"; exit 1; }\n'
             '[ -z "$(git -C "$REPO" status --porcelain --untracked-files=no 2>/dev/null)" ] || { say "$ID ABORT: $REPO has tracked changes"; exit 1; }\n'
             'say "$ID: harness HEAD $(git -C "$REPO" rev-parse HEAD) in $REPO (a worktree, no pull)"\n', "pull")
    t = once(t, 'W="$REPO/bindings/python/dist/', 'W="$LIVE_REPO/bindings/python/dist/', "wheel path")
    t = once(t, "REPS=5   # fixed at generation (make_2611_stages --reps)\n",
             "REPS=%d   # CrateDB OLTP rerun: n=%d (the source stage was generated at 5)\n" % (reps, reps), "REPS")
    t = once(t, "REPSTATE=$HOME/rep-state-2026-11-$PIN.tsv\n",
             "REPSTATE=$HOME/rep-state-2026-11-$PIN-crateoltp.tsv   # own file, never seeded: rep 1 really runs, later reps only after a clean rep 1\n", "REPSTATE")
    t = once(t, 'RF="runs_page_${PIN}_2611.jsonl"   # land_stage.py pulls this exact name; the\n',
             'RF="runs_page_${PIN}_2611_crateoltp.jsonl"   # OWN rows file: land_stage.py pulls the exact name without the suffix, so nothing of the chain is touched. The old comment follows: the\n', "RF")
    r, s_ = cfg["caps"]["relaxed"], cfg["caps"]["strict"]
    t = loop.sub(lambda _m: ('for BE in $BACKENDS; do\n'
                             '  run_cell "l1tpc/%s/$BE/oltp" %s %d "$BE" oltp "BENCH_TPC_SF=%s"\n'
                             '  run_cell "l1tpc/%s/$BE/oltp strict" %s %d "$BE" oltp "BENCH_TPC_SF=%s" "--durability strict"\n'
                             'done\n') % (scale, scale, r, cfg["sf"], scale, scale, s_, cfg["sf"]), t, count=1)
    labs = " ".join('"%s"' % x for x in (label(scale, False), label(scale, True)))
    t = once(t, 'say "$ID finished"   # the EXIT trap writes the ALL-DONE marker\n',
             'python3 -I "$HOME/stages-2611c/crateoltp/crateoltp_helper.py" count "$R/results/$RF" "$PASS" %s >> "$S" 2>&1 || '
             '{ say "$ID ABORT: a planned cell has no clean OLTP row at rep $PASS in $RF (no finished line: the driver stops)"; exit 1; }\n'
             'say "$ID finished"   # the EXIT trap writes the ALL-DONE marker\n' % labs, "finished")
    return t


def sha256_of(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def sources(stages_dir):
    out = {}
    for sid, want in SRC_SHA.items():
        f = os.path.join(stages_dir, sid + ".sh")
        if not os.path.exists(f):
            die("no source stage %s" % f)
        if sha256_of(f) != want and os.environ.get("CRATEOLTP_ALLOW_SRC_CHANGE") != "1":
            die("source stage %s changed since it was read (sha256 differs): tell the parent" % f)
        out[sid] = open(f).read()
    return out


def gen(out_dir, stages_dir, sha, reps):
    os.makedirs(out_dir, exist_ok=True)
    src = sources(stages_dir)
    order = []
    for p, scale, sid, nid, labs in plan(reps):
        t = patch(src[sid], p, scale, sha, reps)
        compile_bash(t, nid)
        dst = os.path.join(out_dir, nid + ".sh")
        open(dst + ".new", "w").write(t)
        os.chmod(dst + ".new", 0o755)
        os.replace(dst + ".new", dst)
        d = "".join(difflib.unified_diff(src[sid].splitlines(True), t.splitlines(True), "%s.sh (live source)" % sid, "%s.sh (derived)" % nid))
        open(os.path.join(out_dir, nid + ".diff"), "w").write(d)
        order.append(nid)
    open(os.path.join(out_dir, "ORDER.txt"), "w").write("".join(x + "\n" for x in order))
    open(os.path.join(out_dir, "plan.tsv"), "w").write("".join("%d\t%s\t%s\t%s\t%s\n" % (p, sc, sid, nid, ";".join(l)) for p, sc, sid, nid, l in plan(reps)))
    open(os.path.join(out_dir, "SOURCES.sha256"), "w").write("".join("%s  %s.sh\n" % (v, k) for k, v in sorted(SRC_SHA.items())))
    open(os.path.join(out_dir, "crateoltp_helper.py"), "w").write(open(os.path.abspath(__file__)).read())
    open(os.path.join(out_dir, "run_crateoltp.sh"), "w").write(open(os.path.join(HERE, "run_crateoltp.sh")).read())
    open(os.path.join(out_dir, "HARNESS_SHA"), "w").write(sha + "\n")
    return order


def compile_bash(text, name):
    r = subprocess.run(["bash", "-n"], input=text, text=True, capture_output=True)
    if r.returncode:
        die("bash -n failed on %s: %s" % (name, r.stderr.strip()[:300]))


def static(out_dir, sha, reps):
    n = 0
    for p, scale, sid, nid, labs in plan(reps):
        f = os.path.join(out_dir, nid + ".sh")
        t = open(f).read()
        compile_bash(t, nid)
        cfg = SIZES[scale]
        cells = re.findall(r'^[ \t]*run_cell "([^"]+)" (\S+) (\d+) "\$BE" (\S+) "([^"]*)"(?: "([^"]*)")?$', t, re.M)
        want = [(label(scale, False).replace("cratedb_tpc", "$BE"), scale, str(cfg["caps"]["relaxed"]), "oltp", "BENCH_TPC_SF=" + cfg["sf"], None),
                (label(scale, True).replace("cratedb_tpc", "$BE"), scale, str(cfg["caps"]["strict"]), "oltp", "BENCH_TPC_SF=" + cfg["sf"], "--durability strict")]
        got = [(a, b, c, d, e, f_ or None) for a, b, c, d, e, f_ in cells]
        if got != want:
            die("%s: run_cell lines %s, expected %s" % (nid, got, want))
        for s, k in (("ID=%s\n" % nid, 1), ("RERUN_SHA=%s\n" % sha, 1), ("REPS=%d " % reps, 1), ("-crateoltp.tsv", 1), ("_2611_crateoltp.jsonl", 1), ("exec < /dev/null", 1),
                     ("git pull -q", 0), ("while ! grep -qx", 0), ('BACKENDS="cratedb_tpc"\n', 1), ("olap\"", 0), (WHEEL_SHA, 1), ("count \"$R/results/$RF\"", 1)):
            if t.count(s) != k:
                die("%s: %r found %dx, expected %d" % (nid, s, t.count(s), k))
        if t.count(CRATE_IMAGE) < 2 or "BENCH_CPU_DMA_LATENCY_US" not in t:
            die("%s: the comparator image digest or the DMA latency export is missing" % nid)
        cands = [os.path.join(d, sid + ".sh") for d in (os.environ.get("CRATEOLTP_STAGES"), os.path.join(HERE, "sources"), os.path.join(HOME, "stages-2611c")) if d]
        src_t = open(next(c for c in cands if os.path.exists(c))).read()
        removed = [l for l in difflib.ndiff(src_t.splitlines(), t.splitlines()) if l.startswith("- ")]
        ok = ("# q", "ID=", "while ! grep", 'say "$ID: q', "REPO=", 'cd "$REPO" && git pull', "W=", "REPS=", "REPSTATE=", "RF=", "  run_cell", 'say "$ID START', "for BE in", "done", "say \"$ID finished\"")
        bad = [l for l in removed if not l[2:].startswith(ok)]
        if bad:
            die("%s: lines of the source were removed that no edit accounts for: %s" % (nid, bad[:3]))
        n += 1
    print("static: OK (%d stage(s), nothing run)" % n)


def rows(path):
    out = []
    if os.path.exists(path):
        for line in open(path, errors="replace"):
            try:
                out.append(json.loads(line))
            except ValueError:
                pass
    return out


def pick(rs, rid):
    hit = [r for r in rs if r.get("run_id") == rid]
    return max(hit, key=lambda r: r.get("ts_utc") or "") if hit else None


def problems_of(r, strict):
    """Why this row is not a clean CrateDB OLTP row (empty list: clean)."""
    if not r:
        return ["no row"]
    bad = []
    for k, v in (("rc", 0), ("engine_commit", PIN9), ("instrument", "2026-11"), ("durability_class", "strict" if strict else "relaxed")):
        if r.get(k) != v:
            bad.append("%s=%r, want %r" % (k, r.get(k), v))
    if r.get("error"):
        bad.append("error=%r" % r.get("error"))
    want = "REQUEST" if strict else "ASYNC"
    for k in ("cratedb_translog_durability", "cratedb_crud_translog_durability"):
        if r.get(k) != want:
            bad.append("%s=%r, want %r" % (k, r.get(k), want))
    for d in TXN_DIGESTS:
        if not str(r.get("res_%s_digest" % d, "")).startswith("unexpressible: "):
            bad.append("res_%s_digest is not a declared absence" % d)
    for k in ("neworder_p50_ms", "payment_p50_ms", "oltp_ops_per_s"):
        if r.get(k) is not None:
            bad.append("%s printed for a transaction CrateDB cannot run" % k)
    for op in ("insert", "read", "update", "delete"):
        if not isinstance(r.get("crud_%s_p50_ms" % op), (int, float)):
            bad.append("crud_%s_p50_ms missing" % op)
    if not r.get("cratedb_txn_probe"):
        bad.append("no cratedb_txn_probe")
    return bad


def cmd_count(path, p, labs):
    rs, bad = rows(path), 0
    for lab in labs:
        m = re.fullmatch(r"l1tpc/(tpch1|tpch10)/cratedb_tpc/oltp( strict)?", lab)
        if not m:
            die("not a CrateDB OLTP label: %r" % lab)
        r = pick(rs, run_id(m.group(1), bool(m.group(2)), p))
        why = problems_of(r, bool(m.group(2)))
        print(("CELL ok   " if not why else "CELL FAIL ") + "%s rep %d%s" % (lab, p, "" if not why else ": " + "; ".join(why)))
        bad += bool(why)
    return 4 if bad else 0


def kept_digests(kept, scale, strict):
    r = pick(kept, "l1tpc_postgres_oltp_%s_r1%s" % (scale, "_dstrict" if strict else ""))
    return {k: r.get(k) for k in ("res_crud_insert_digest", "res_crud_read_digest", "res_crud_update_digest", "res_crud_delete_digest")} if r else {}


def cmd_verify(wt, live_repo, status, sha, reps):
    res = os.path.join(wt, "benchmarks/experiments/results")
    new = rows(os.path.join(res, RF_NAME))
    kept = rows(os.path.join(live_repo, "benchmarks/experiments/results/runs_page_%s_2611.jsonl" % PIN9))
    stat = open(status, errors="replace").read() if os.path.exists(status) else ""
    done = os.path.join(HOME, "stages-2611c/crateoltp/done.list")
    donel = open(done).read().split() if os.path.exists(done) else []
    bad = 0
    head = subprocess.run(["git", "-C", wt, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    if head != sha:
        print("PROBLEM worktree %s is at %r, not %s" % (wt, head, sha))
        bad += 1
    for p, scale, sid, nid, labs in plan(reps):
        if nid not in donel:
            print("NOT in done.list: %s" % nid)
            bad += 1
        if "] %s: harness HEAD %s " % (nid, sha) not in stat:
            print("NO 'harness HEAD %s' STATUS line for %s" % (sha, nid))
            bad += 1
        for strict in (False, True):
            r = pick(new, run_id(scale, strict, p))
            why = problems_of(r, strict)
            if r:
                if r.get("cpu_dma_latency_us") != 10 or r.get("cpuset") != "0-11" or r.get("bench_host") != "mini":
                    why.append("dma=%r cpuset=%r host=%r" % (r.get("cpu_dma_latency_us"), r.get("cpuset"), r.get("bench_host")))
                if r.get("server_image") and CRATE_IMAGE.split("@")[1][:12] not in str(r.get("server_image")):
                    why.append("server_image %r is not the comparator digest" % r.get("server_image"))
                if not str(r.get("cratedb_crud_read_plan", "")).startswith("Get"):
                    why.append("crud read plan %r does not start with Get (the read may not be a primary-key get)" % r.get("cratedb_crud_read_plan"))
                pg = kept_digests(kept, scale, strict)
                for k, v in pg.items():
                    if v is not None and r.get(k) != v:
                        why.append("%s differs from the kept PostgreSQL row (%s)" % (k, v))
            print("%s %s rep %d%s" % ("OK  " if not why else "FAIL", label(scale, strict), p, "" if not why else ": " + "; ".join(why)))
            bad += bool(why)
    print("informational medians (CrateDB new rows against the kept rows of the other SQL engines; the page reads rows, not this):")
    for scale in SIZES:
        for strict in (False, True):
            for op in ("insert", "read", "update", "delete"):
                k = "crud_%s_p50_ms" % op
                nv = [r[k] for r in new if r.get("lane") == "l1tpc" and r.get("scale") == scale and r.get("workload") == "oltp" and (r.get("durability_class") == "strict") == strict and isinstance(r.get(k), (int, float))]
                line = ["cratedb %.3f (n=%d)" % (statistics.median(nv), len(nv)) if nv else "cratedb none"]
                for be in ("postgres", "mongodb", "sqlite"):
                    kv = [r[k] for r in kept if r.get("backend") == be and r.get("scale") == scale and r.get("workload") == "oltp" and (r.get("durability_class") == "strict") == strict and r.get("rc") == 0 and isinstance(r.get(k), (int, float))]
                    line.append("%s %.3f (n=%d)" % (be, statistics.median(kv), len(kv)) if kv else "%s none" % be)
                print("  %-6s %-7s %-6s %s" % (scale, "strict" if strict else "relaxed", op, ", ".join(line)))
    print("verify: %s" % ("every item ran, every planned cell has its clean row, the stamps and the digests match" if not bad else "%d PROBLEM(s) (see above)" % bad))
    return 1 if bad else 0


def cmd_check(sha, stages, wt, live_repo, reps):
    probs, notes = [], []
    base = subprocess.run(["git", "-C", live_repo, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    if not base.startswith(BASE):
        # The live checkout moved on after comparator pass 3 (the relaunched stage qC49 pulled main on 2026-11-14 04:13 UTC; the chain is dropped since,
        # DECISIONS #335). That is harmless for these cells when BASE is an ancestor of HEAD and none of the files that the cell code of l1tpc
        # imports changed in between; anything else stays a problem.
        anc = subprocess.run(["git", "-C", live_repo, "merge-base", "--is-ancestor", BASE, base], capture_output=True, text=True).returncode == 0
        moved = subprocess.run(["git", "-C", live_repo, "diff", "--name-only", BASE, base, "--", "benchmarks/experiments"], capture_output=True, text=True).stdout.split()
        cell_code = {"benchmarks/experiments/" + n for n in ("l1_tpc.py", "runner.py", "bench_common.py", "budget_lookup.py", "surreal_common.py", "arango_common.py")}
        touched = sorted(cell_code.intersection(moved))
        if anc and not touched:
            notes.append("the live checkout HEAD %s moved on from the comparators' harness commit %s, and none of the cell code files (%s) changed in between (%d other files did: export, page, docs, tests)" % (base[:10], BASE, ", ".join(sorted(n.rsplit("/", 1)[1] for n in cell_code)), len(moved)))
        else:
            probs.append("the live checkout HEAD is %r, not the comparators' harness commit %s%s" % (base, BASE, (" (and cell code changed: %s)" % ", ".join(touched)) if touched else " (BASE is not an ancestor)" if not anc else ""))
    head = subprocess.run(["git", "-C", wt, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    if head != sha:
        probs.append("worktree %s is at %r, not HARNESS_SHA %s (git worktree add --detach, see the runbook)" % (wt, head, sha))
    elif subprocess.run(["git", "-C", wt, "status", "--porcelain", "--untracked-files=no"], capture_output=True, text=True).stdout.strip():
        probs.append("worktree %s has tracked changes" % wt)
    names = subprocess.run(["git", "-C", live_repo, "diff", "--name-only", BASE, sha], capture_output=True, text=True).stdout.split()
    if not names or set(names) - ALLOWED_DIFF:
        probs.append("diff %s..%s touches %s: allowed only %s" % (BASE, sha[:10], sorted(set(names) - ALLOWED_DIFF) or "nothing", sorted(ALLOWED_DIFF)))
    else:
        notes.append("diff-scope guard: %s..%s touches only %s" % (BASE, sha[:10], names))
    try:
        sources(stages)
        notes.append("the six source stages match their recorded sha256")
        for sc, cfg in SIZES.items():
            txt = open(os.path.join(stages, cfg["cap_src"] + ".sh")).read()
            for lab, cap, dur in (("oltp", cfg["caps"]["relaxed"], ""), ("oltp strict", cfg["caps"]["strict"], ' "--durability strict"')):
                if ('run_cell "l1tpc/%s/$BE/%s" %s %d "$BE" oltp "BENCH_TPC_SF=%s"%s\n' % (sc, lab, sc, cap, cfg["sf"], dur)) not in txt:
                    probs.append("%s: the live %s line for %s is not at cap %d any more" % (cfg["cap_src"], lab, sc, cap))
        notes.append("caps equal the other engines' live run_cell caps (qC03, qC05)")
    except SystemExit as e:
        probs.append(str(e))
    for f in (os.path.join(HOME, REPSTATE_NAME), os.path.join(wt, "benchmarks/experiments/results", RF_NAME)):
        notes.append("%s %s" % (f, "exists (a restart: its ok lines are honoured)" if os.path.exists(f) else "does not exist (expected: rep 1 really runs)"))
    wl = os.path.join(live_repo, "bindings/python/dist/arcadedb_embedded-26.10.2-cp312-cp312-manylinux_2_34_x86_64.whl")
    if not os.path.exists(wl) or sha256_of(wl) != WHEEL_SHA:
        probs.append("the pinned wheel %s is missing or not sha256 %s" % (wl, WHEEL_SHA))
    ps = subprocess.run(["ps", "-eo", "pid=,stat=,etimes=,args="], capture_output=True, text=True).stdout
    live = [l.strip()[:150] for l in ps.splitlines() if re.search(r"bash q[A-Z]+[0-9]+\.sh|runner\.py|run_post|seq_relaunch|run_crateoltp", l) and "ps -eo" not in l]
    notes.append("processes now (the driver waits for idle by itself): " + (" || ".join(live) or "none"))
    for n in notes:
        print("  ok/info: " + n)
    for x in probs:
        print("  PROBLEM: " + x)
    print("check: no problem" if not probs else "check: %d problem(s)" % len(probs))
    return 0


def need_sha():
    sha = os.environ.get("HARNESS_SHA", "")
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        die("HARNESS_SHA is unset or not 40 hex: there is no default, a default would verify the wrong commit")
    return sha


def main(argv):
    mode = argv[0] if argv else ""
    reps = int(os.environ.get("CRATEOLTP_REPS", REPS_DEFAULT))
    stages = os.environ.get("CRATEOLTP_STAGES", os.path.join(HOME, "stages-2611c"))
    wt = os.environ.get("CRATEOLTP_WT", os.path.join(HOME, "crateoltp-wt"))
    live = os.environ.get("CRATEOLTP_LIVE_REPO", os.path.join(HOME, "repos/humemai/arcadedb-embedded-python"))
    gen_dir = os.environ.get("CRATEOLTP_GEN", os.path.join(HERE, "generated"))
    if mode == "gen-only":
        d = os.path.join(HERE, "generated-gen-only")
        os.environ["CRATEOLTP_STAGES"] = os.path.join(HERE, "sources")
        order = gen(d, os.path.join(HERE, "sources"), DUMMY, reps)
        open(os.path.join(d, "GEN-ONLY-DUMMY-SHA"), "w").write("generated with an all-zero harness sha: check, install and verify refuse this folder\n")
        static(d, DUMMY, reps)
        print("gen-only: %d stage(s): %s" % (len(order), " ".join(order)))
    elif mode == "gen":
        sha = need_sha()
        print("gen: %d stage(s) in %s: %s" % (len(gen(gen_dir, stages, sha, reps)), gen_dir, " ".join(x[3] for x in plan(reps))))
    elif mode == "static":
        sha = need_sha()
        if os.path.exists(os.path.join(gen_dir, "GEN-ONLY-DUMMY-SHA")):
            die("%s is a gen-only folder" % gen_dir)
        static(gen_dir, sha, reps)
    elif mode == "check":
        return cmd_check(need_sha(), stages, wt, live, reps)
    elif mode == "install":
        sha = need_sha()
        dst = os.path.join(stages, "crateoltp")
        if open(os.path.join(gen_dir, "HARNESS_SHA")).read().strip() != sha or os.path.exists(os.path.join(gen_dir, "GEN-ONLY-DUMMY-SHA")):
            die("the generated folder is not for this HARNESS_SHA (run gen)")
        static(gen_dir, sha, reps)
        files = ["ORDER.txt", "crateoltp_helper.py", "run_crateoltp.sh"] + [p[3] + ".sh" for p in plan(reps)]
        print("install: would write NEW files in %s: %s" % (dst, " ".join(files)))
        if "--apply" not in argv:
            print("(print only: rerun with --apply)")
            return 0
        if os.path.exists(dst):
            die("%s exists already (a new directory or nothing)" % dst)
        os.makedirs(dst)
        for f in files:
            data = open(os.path.join(gen_dir, f)).read()
            open(os.path.join(dst, f + ".new"), "w").write(data)
            os.chmod(os.path.join(dst, f + ".new"), 0o755)
        for f in files:
            os.replace(os.path.join(dst, f + ".new"), os.path.join(dst, f))
        print("install done: %s (no go file written: the owner writes ~/CRATEOLTP.go)" % dst)
    elif mode == "verify":
        return cmd_verify(wt, live, os.path.join(HOME, "STATUS.txt"), need_sha(), reps)
    elif mode == "plan":
        for p, sc, sid, nid, labs in plan(reps):
            print("%d\t%s\t%s\t%s\t%s" % (p, sc, sid, nid, ";".join(labs)))
    elif mode == "count":
        return cmd_count(argv[1], int(argv[2]), argv[3:])
    else:
        sys.exit("usage: cratedb_oltp.py gen-only | gen | static | check | install [--apply] | verify | plan | count")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
