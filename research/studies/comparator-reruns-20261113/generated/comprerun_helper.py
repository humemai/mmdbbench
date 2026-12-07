import json, os, re, statistics, sys

PIN9 = "e85469273"
SHA40 = "e854692736b48971f92dff78a1e727bc570bb6a2"
CELLS = {   # label: (lane, scale, backend, workload, strict, cap the SOURCE stage line carries: asserted, never substituted)
    "l2/sf1/pgage_graph/oltp": ("l2", "sf1", "pgage_graph", "oltp", False, 3600),
    "l2/sf1/pgage_graph/oltp strict": ("l2", "sf1", "pgage_graph", "oltp", True, 3600),
    "l2/sf1full/pgage_graph/olap": ("l2", "sf1full", "pgage_graph", "olap", False, 7200),
    "l1tpc/tpch1/sqlite/oltp": ("l1tpc", "tpch1", "sqlite", "oltp", False, 1800),
    "l1tpc/tpch1/postgres/olap": ("l1tpc", "tpch1", "postgres", "olap", False, 7326),
}
K = list(CELLS)
GROUPS = [   # (group, {pass: source stage}, labels, rows file kind)
    (1, {1: "qC01", 2: "qC09", 3: "qC17"}, K[0:2], "runs"),
    (2, {1: "qC07", 2: "qC15", 3: "qC23"}, K[2:3], "runs"),
    (3, {1: "qC03", 2: "qC11", 3: "qC19"}, K[3:5], "control"),
]
PASSES = (1, 2, 3)
RFILE = {"runs": "runs_page_%s_2611.jsonl" % PIN9, "control": "control_%s_2611.jsonl" % PIN9}
METRICS = {   # control comparison only (informational): higher_is_better flag not needed, the ratio is printed
    "l1tpc/tpch1/sqlite/oltp": ["oltp_ops_per_s", "build_s"],
    "l1tpc/tpch1/postgres/olap": ["build_s", "q1_ms", "q6_ms", "top_parts_ms", "ship_mode_ms", "by_month_ms"],
}
ENV_WANT = {"BENCH_CPU_DMA_LATENCY_US": "10", "BENCH_INSTRUMENT": "2026-11", "ARCADEDB_ENGINE_COMMIT": PIN9, "BENCH_CPUSET": "0-11",
            "BENCH_HOST": "mini", "ARCADEDB_SERVER_IMAGE": "arcadedb-c25:" + PIN9}
ENV_SAME_AS_KEPT = ("ARCADEDB_WHEEL", "BENCH_DATA", "BENCH_GRAPH_SOURCE")


def group(g):
    for x in GROUPS:
        if x[0] == g:
            return x
    sys.exit("no group %s" % g)


def new_id(p, g):
    return "qRC%d%d" % (p, g)


def run_id(label, rep):
    lane, scale, be, wl, strict, _c = CELLS[label]
    return "%s_%s_%s_%s_r%d%s" % (lane, be, wl, scale, rep, "_dstrict" if strict else "")


def rows(path):
    out = []
    if not os.path.exists(path):
        return out
    for line in open(path, errors="replace"):
        line = line.strip()
        if line:
            try:
                out.append(json.loads(line))
            except ValueError:
                pass
    return out


def pick(rs, rid):
    hit = [r for r in rs if r.get("run_id") == rid]
    return max(hit, key=lambda r: r.get("ts_utc") or "") if hit else None


def clean(r):
    return bool(r) and r.get("rc") == 0 and not r.get("error") and r.get("engine_commit") == PIN9 and r.get("instrument") == "2026-11"


def cmd_plan(a):
    for p in PASSES:
        for g, srcs, labs, kind in GROUPS:
            print("\t".join([str(p), str(g), srcs[p], new_id(p, g), kind, ";".join(labs)]))
    return 0


def once(t, anchor, new, what):
    n = t.count(anchor)
    if n != 1:
        sys.exit("anchor for %s found %dx, expected 1: %r" % (what, n, anchor[:100]))
    return t.replace(anchor, new)


RUN_CELL = re.compile(r'^[ \t]*run_cell "([^"]+)" (\S+) (\S+) ("\$BE"|\S+) (\S+)', re.M)


def caps_of(t, label):
    """Every (backend, scale, cap, workload) a run_cell line of the stage gives to this label (the stage loops `for BE in $BACKENDS`)."""
    bl = re.findall(r'^BACKENDS="([^"]*)"$', t, re.M)
    if len(bl) != 1:
        sys.exit("BACKENDS line found %dx, expected 1" % len(bl))
    bes = bl[0].split()
    hits = []
    for lab, scale, cap, be, wl in RUN_CELL.findall(t):
        for b in (bes if be == '"$BE"' else [be.strip('"')]):
            if lab.replace("$BE", b) == label:
                hits.append((b, scale, cap, wl))
    return hits


def cmd_patch(a):
    src, dst, p, g, baked, sha, phase_ts = a[0], a[1], int(a[2]), int(a[3]), a[4], a[5], a[6] == "1"
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        sys.exit("RERUN_SHA is not 40 hex: %r" % sha)
    _g, srcs, labs, kind = group(g)
    old, nid = srcs[p], new_id(p, g)
    t0 = open(src).read()
    t = t0
    # facts the source must have BEFORE any patch (all asserted, nothing assumed)
    if re.findall(r"^PASS=(\d+) ", t, re.M) != [str(p)]:
        sys.exit("%s is not pass %d" % (src, p))
    for what, s in (("engine pin line", "SHA=%s\n" % SHA40), ("instrument", "export BENCH_INSTRUMENT=2026-11\n"),
                    ("cpuset", "export BENCH_CPUSET=0-11 BENCH_GRAPH_SOURCE=ldbc\n")):
        if t.count(s) != 1:
            sys.exit("source has %r %dx, expected 1" % (what, t.count(s)))
    if re.search(r"^[ \t]*CENSORED_AT\[", t, re.M):
        sys.exit("a CENSORED_AT seed line exists in the source: the rerun must not inherit a censoring")
    caps = []
    for lab in labs:
        lane, scale, be, wl, _st, want = CELLS[lab]
        hits = caps_of(t, lab)
        if len(hits) != 1:
            sys.exit("label %r has %d run_cell line(s) in %s, expected 1" % (lab, len(hits), src))
        b, sc, cap, w = hits[0]
        if (b, sc, w) != (be, scale, wl) or cap != str(want):
            sys.exit("label %r: source carries %s, expected backend %s scale %s workload %s cap %d (no cap substitution is allowed)" % (lab, hits[0], be, scale, wl, want))
        caps.append("%s cap=%s" % (lab, cap))
    # the patches
    wait = re.findall(r'^while ! grep -qx "([^"]+) ALL-DONE" "\$S" 2>/dev/null; do sleep 300; done\nsay "\$ID: \1 finished, taking the machine"\n', t, re.M)
    if len(wait) != 1:
        sys.exit("predecessor wait found %dx, expected 1" % len(wait))
    wait_re = re.compile(r'^while ! grep -qx "[^"]+ ALL-DONE" "\$S" 2>/dev/null; do sleep 300; done\nsay "\$ID: [^\n]* finished, taking the machine"\n', re.M)
    extra = ("# COMPARATOR RERUN (derived by stage-comparator-reruns.sh from %s, pass %d, group %d): only the labels named in run_cell's filter run; caps, pins and checks are the source's.\n" % (old, p, g))
    if "BENCH_CPU_DMA_LATENCY_US" in t:
        sys.exit("the source already exports BENCH_CPU_DMA_LATENCY_US: review how it is set before deriving")
    extra += "export BENCH_CPU_DMA_LATENCY_US=${BENCH_CPU_DMA_LATENCY_US:-10}  # DECISIONS #234: the source stage got it from its launcher; the post2 driver has none; the kept rows ran at 10 us\n"
    extra += "exec < /dev/null   # the post2 driver gives every stage ORDER.txt as stdin; a read here would eat the next items\n"
    if phase_ts:
        extra += "export BENCH_PHASE_TS=1   # wall clock on PHASE lines (mmdbbench#24), log text only\n"
    t = once(t, "# %s. " % old, "# %s. " % nid, "header id")
    t = once(t, "ID=%s\n" % old, "ID=%s\n" % nid + extra, "ID")
    t = once(t, "REPO=$HOME/repos/humemai/arcadedb-embedded-python\n",
             "REPO=$HOME/comprerun-wt   # a dedicated worktree at RERUN_SHA, never the live checkout (no git pull: a merge to main must not reach this stage)\n"
             "LIVE_REPO=$HOME/repos/humemai/arcadedb-embedded-python   # read only here: its dist/ holds the pinned wheel (gitignored, so not in a worktree)\n"
             "RERUN_SHA=%s\n" % sha, "REPO line")
    t = wait_re.sub("[ -e \"$HOME/COMPRERUN.go\" ] || { say \"$ID NOSTART: no $HOME/COMPRERUN.go (the owner's go for the comparator reruns)\"; exit 0; }\n"
                    "say \"$ID: comparator rerun stage, run by the post2 driver\"\n", t, count=1)
    t = once(t, 'cd "$REPO" && git pull -q --ff-only || { say "$ID ABORT: pull"; exit 1; }\n',
             'cd "$REPO" || { say "$ID ABORT: no worktree $REPO"; exit 1; }\n'
             '[ "$(git -C "$REPO" rev-parse HEAD 2>/dev/null)" = "$RERUN_SHA" ] || { say "$ID ABORT: $REPO is not at RERUN_SHA $RERUN_SHA (no pull: the worktree is pinned)"; exit 1; }\n'
             '[ -z "$(git -C "$REPO" status --porcelain --untracked-files=no 2>/dev/null)" ] || { say "$ID ABORT: $REPO has tracked changes"; exit 1; }\n'
             'say "$ID: harness HEAD $(git -C "$REPO" rev-parse HEAD) in $REPO (a worktree, no pull)"\n', "pull line")
    t = once(t, 'W="$REPO/bindings/python/dist/', 'W="$LIVE_REPO/bindings/python/dist/', "wheel path")
    t = once(t, "REPS=5   # fixed at generation (make_2611_stages --reps)\n",
             "REPS=3   # comparator rerun: n=3 (the source stage was generated at 5)\n", "REPS")
    t = once(t, "REPSTATE=$HOME/rep-state-2026-11-$PIN.tsv\n",
             "REPSTATE=$HOME/rep-state-2026-11-$PIN-comprerun.tsv   # comparator rerun: its own file, never seeded; the live rep-state is not read or written\n", "REPSTATE")

    def flt(ls):
        return "|".join('"%s"' % x for x in ls) if ls else '""'

    t = once(t, "  local dur=${7:-}\n",
             "  local dur=${7:-}\n  case \"$label\" in " + flt(labs) + ") ;; *) return 0 ;; esac   # comparator rerun: only the cells this file names\n", "run_cell filter")
    t = once(t, "  local label=$1 scale=$2 cap=$3 be=$4 wl=$5 drv=$6 outdir=$7 orf=$8 oreps=$9 oenv=${10}\n",
             "  local label=$1 scale=$2 cap=$3 be=$4 wl=$5 drv=$6 outdir=$7 orf=$8 oreps=$9 oenv=${10}\n  case \"$label\" in \"\") ;; *) return 0 ;; esac   # comparator rerun: no overlay\n",
             "run_overlay filter")
    if kind == "control":
        t = once(t, 'RF="runs_page_${PIN}_2611.jsonl"   # land_stage.py pulls this exact name; the\n',
                 'RF="control_${PIN}_2611.jsonl"   # CONTROL (FAIRNESS F9): never a runs_page_* name; the file land_stage.py pulls is not touched. The old comment follows: the\n',
                 "RF line (control)")
    check = ('python3 -I "%s/comprerun_helper.py" count "$R/results/$RF" "$PASS" %s >> "$S" 2>&1 || '
             '{ say "$ID ABORT: a planned cell has no clean headline row at rep $PASS in $RF (no finished line: the driver stops, the hold stays)"; exit 1; }\n') % (
                 baked, " ".join('"%s"' % x for x in labs))
    t = once(t, 'say "$ID finished"   # the EXIT trap writes the ALL-DONE marker\n', check + 'say "$ID finished"   # the EXIT trap writes the ALL-DONE marker\n', "row check before finished")
    # the result must say what it promises
    def lines(x):
        return [l for l in x.splitlines() if re.match(r'[ \t]*run_cell "', l)]
    if lines(t) != lines(t0) or not lines(t):
        sys.exit("a run_cell line changed: no cap or argument may move")
    if re.findall(r'^RF="runs_page_', t, re.M) and kind == "control":
        sys.exit("control stage still writes runs_page_*")
    for s, n in (("git pull -q", 0), ("ID=%s\n" % nid, 1), ("RERUN_SHA=%s\n" % sha, 1), ("REPS=3 ", 1), ("-comprerun.tsv", 1), ("exec < /dev/null", 1),
                 ("export BENCH_CPU_DMA_LATENCY_US=", 1), ("BENCH_INSTRUMENT=2026-11\n", 1), ("SHA=%s\n" % SHA40, 1), ("--timeout \"$cap\"", t0.count("--timeout \"$cap\"")),
                 ("while ! grep -qx", 0)):
        if t.count(s) != n:
            sys.exit("post-patch check: %r found %dx, expected %d" % (s, t.count(s), n))
    if dst != "-":
        open(dst + ".new", "w").write(t)
        os.chmod(dst + ".new", 0o755)
    print("%s: %s <- %s, %d cell(s); %s; predecessor wait on %s replaced by the go guard" % (dst + ".new" if dst != "-" else "(dry)", nid, old, len(labs), "; ".join(caps), wait[0]))
    return 0


def cmd_count(a):
    path, p, labs = a[0], int(a[1]), a[2:]
    rs = rows(path)
    bad = 0
    for lab in labs:
        r = pick(rs, run_id(lab, p))
        ok = clean(r)
        print(("CELL ok   " if ok else "CELL FAIL ") + "%s rep %d: %s" % (lab, p, "clean headline row (rc 0, no error, engine_commit %s)" % PIN9 if ok else
              ("no row %s in %s" % (run_id(lab, p), os.path.basename(path)) if not r else "row %s rc=%r error=%r engine_commit=%r" % (r.get("run_id"), r.get("rc"), r.get("error"), r.get("engine_commit")))))
        bad += 0 if ok else 1
    return 4 if bad else 0


def cmd_scope(a):
    names = [x.strip() for x in sys.stdin if x.strip()]
    ok = set("benchmarks/experiments/" + n for n in ("l2_graph.py", "graph_common.py", "bench_common.py", "page_check.py"))
    bad = [n for n in names if n not in ok and not re.fullmatch(r"benchmarks/experiments/test_[A-Za-z0-9_]+\.py", n)]
    for n in bad:
        print("  out of scope: " + n)
    print("diff names: %d, out of scope: %d" % (len(names), len(bad)))
    return 1 if bad else 0


def load_env(resdir, r):
    mf = os.path.join(resdir, "manifest-%s.json" % (r or {}).get("manifest"))
    if not r or not os.path.exists(mf):
        return None, mf
    return json.load(open(mf)).get("runner_env", {}), mf


def cmd_verify(a):
    wt_res, kept_path = a[0], a[1]
    kept = rows(kept_path)
    kept_dir = os.path.dirname(os.path.abspath(kept_path))
    bad = 0
    news = {k: rows(os.path.join(wt_res, f)) for k, f in RFILE.items()}
    stray = [r.get("run_id") for r in news["runs"] if str(r.get("run_id", "")).startswith("l1tpc_")]
    if stray:
        print("PROBLEM control rows in the runs file: %s" % stray)
        bad += 1
    for p in PASSES:
        for g, _srcs, labs, kind in GROUPS:
            for lab in labs:
                r = pick(news[kind], run_id(lab, p))
                if not clean(r):
                    print("FAIL %s rep %d: %s" % (lab, p, "no row" if not r else "rc=%r error=%r engine_commit=%r instrument=%r" % (r.get("rc"), r.get("error"), r.get("engine_commit"), r.get("instrument"))))
                    bad += 1
                    continue
                env, mf = load_env(wt_res, r)
                kr = pick(kept, run_id(lab, 1))
                kenv, _kmf = load_env(kept_dir, kr)
                problems = []
                if r.get("cpu_dma_latency_us") != 10 or r.get("cpuset") != "0-11" or r.get("bench_host") != "mini":
                    problems.append("row dma=%r cpuset=%r host=%r" % (r.get("cpu_dma_latency_us"), r.get("cpuset"), r.get("bench_host")))
                if env is None:
                    problems.append("manifest %s missing" % mf)
                else:
                    problems += ["%s=%r, want %r" % (k, env.get(k), v) for k, v in ENV_WANT.items() if env.get(k) != v]
                    problems += ["%s missing" % k for k in ("BENCH_PRECELL_GATE_MAX_C", "BENCH_PRECELL_GATE_OK") if k not in env]
                    if kenv:
                        problems += ["%s=%r, the kept row's manifest has %r" % (k, env.get(k), kenv.get(k)) for k in ENV_SAME_AS_KEPT if env.get(k) != kenv.get(k)]
                    else:
                        print("  note: no kept manifest to compare for %s" % lab)
                print("%s %s rep %d: clean, ts %s, image %s, kept rep 1 image %s%s" % ("OK  " if not problems else "FAIL", lab, p, r.get("ts_utc"), str(r.get("server_image"))[:19],
                      str((kr or {}).get("server_image"))[:19], "" if not problems else "; " + "; ".join(problems)))
                bad += 1 if problems else 0
    print("control vs kept rows (informational; the F9 verdict is the owner's):")
    for lab in K[3:5]:
        new_rows = [pick(news["control"], run_id(lab, p)) for p in PASSES]
        kept_rows = [x for x in (pick(kept, run_id(lab, p)) for p in range(1, 6)) if clean(x)]
        for m in METRICS[lab]:
            nv = [x.get(m) for x in new_rows if clean(x) and isinstance(x.get(m), (int, float))]
            kv = [x.get(m) for x in kept_rows if isinstance(x.get(m), (int, float))]
            if nv and kv:
                nm, km = statistics.median(nv), statistics.median(kv)
                print("  %-27s %-16s new median %.4g (n=%d), kept median %.4g (n=%d), ratio %.3f" % (lab, m, nm, len(nv), km, len(kv), nm / km if km else float("nan")))
            else:
                print("  %-27s %-16s no values (new n=%d, kept n=%d)" % (lab, m, len(nv), len(kv)))
    print("verify rows: %s" % ("OK" if not bad else "%d PROBLEM(s)" % bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit({"plan": cmd_plan, "patch": cmd_patch, "count": cmd_count, "scope": cmd_scope, "verify": cmd_verify}[sys.argv[1]](sys.argv[2:]))
