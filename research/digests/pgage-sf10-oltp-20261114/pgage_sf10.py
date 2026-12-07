#!/usr/bin/env python3
"""pgage_sf10.py (2026-11-14, DRAFT, NOT INSTALLED, NOT RUN ON THE MINI): the generator, the row checks and the hours for the PG+AGE sf10 OLTP rerun.

Two cells that were never run because of a rule our own harness fault triggered (the sf1 cells failed on an unbudgeted untimed visited probe, so the cap rule
of DECISIONS #188 said "censored at sf1, so censored here too"): l2/sf10/pgage_graph/oltp (relaxed) and l2/sf10/pgage_graph/oltp strict, comparator pin e85469273.
Pattern and code are the sf1 rerun kit's (repros/comparator-reruns-20261113/stage-comparator-reruns.sh), copied and adapted, that kit is not changed.

Subcommands (stdlib only, python 3.8+, runs on the laptop under `uv run --no-project python -I` and on the mini under `python3 -I`):
  plan                                          the three derived stages, one TSV line each
  patch SRC DST PASS BAKED SHA40 CAPRULE        derive stage qPG0<PASS> from the source stage (DST '-' = dry run); asserts anchors once, run_cell lines equal, caps equal to the source AND the cap rule
  count ROWS PASS REPSTATE LABEL...             the row check the derived stage runs before `finished` (clean or capped is a result; anything else exits 4)
  verify RESDIR SF1ROWS REPSTATE                after the run: every cell and rep, row stamps, manifest env, config equal to the sf1 rerun rows
  hours [--markdown]                            the cap hours, by arithmetic from the caps
  static GENDIR STAGES SHA40                    parse-only comparison of the derived stages with their sources
"""
import difflib
import json
import math
import os
import re
import sys

PIN9 = "e85469273"
SHA40 = "e854692736b48971f92dff78a1e727bc570bb6a2"
GO = "PGAGESF10.go"
RFILE = "runs_page_%s_2611_pgagesf10.jsonl" % PIN9
REPSTATE_NAME = "rep-state-2026-11-%s-pgagesf10.tsv" % PIN9
GATE_CAP_S = 900       # the stage's GATE_WAIT_CAP_S: the temperature gate waits at most this long before every cell
STAGE_ALLOWANCE_S = 600  # an ALLOWANCE (not a measurement) for image pin checks, build_images.sh and the START lines of one stage
CELLS = {  # label: cap the SOURCE stage line carries (asserted, never substituted) and its key in cap_rule_2610.json
    "l2/sf10/pgage_graph/oltp": {"lane": "l2", "scale": "sf10", "backend": "pgage_graph", "workload": "oltp", "strict": False, "cap": 8685, "rule": "l2|sf10|oltp|"},
    "l2/sf10/pgage_graph/oltp strict": {"lane": "l2", "scale": "sf10", "backend": "pgage_graph", "workload": "oltp", "strict": True, "cap": 9031, "rule": "l2|sf10|oltp|strict"},
}
LABELS = list(CELLS)
SOURCES = {1: "qC01", 2: "qC09", 3: "qC17"}
SRC_SHA = {  # sha256 of the source stage files as read on the mini on 2026-11-14 (equal to the sf1 rerun kit's table)
    "qC01": "56498c0492bddfac94f0725b677ba0d71a002230e46432677108f3b619d07c17",
    "qC09": "a0ddeec60df72c8e8b0c938a9544523b898de95aa3e3e912eec8398eeafc04b4",
    "qC17": "1601cc6f0195e95f88ddefb6b0f5f81b4d70339ffbd3690e8ff2d9386652e0e7",
}
ENV_WANT = {"BENCH_CPU_DMA_LATENCY_US": "10", "BENCH_INSTRUMENT": "2026-11", "ARCADEDB_ENGINE_COMMIT": PIN9, "BENCH_CPUSET": "0-11",
            "BENCH_HOST": "mini", "ARCADEDB_SERVER_IMAGE": "arcadedb-c25:" + PIN9}
ENV_SAME_AS_SF1 = ("ARCADEDB_WHEEL", "BENCH_DATA", "BENCH_GRAPH_SOURCE")
CONFIG_SAME_AS_SF1 = ("engine_version", "server_image_ref", "server_cpuset", "cpuset", "topology", "query_language")
# server_cmd and mem_cap are NOT the same at the two scales and must not be: PROTOCOL.md (PG+AGE row) fits the PostgreSQL memory knobs to the tier's server cap (shared_buffers a quarter, effective_cache_size
# three quarters, maintenance_work_mem half, work_mem the same share of the cap at every tier), and the tier caps are 8g at sf1 and 24g at sf10 (dbbench experiments/l2_graph.py: "the 24g the sf10 tier gives a server").
# So the check is: the cap is the tier's, every memory knob is the sf1 rerun row's times the cap ratio, every other option is equal. (Corrected 2026-11-15: the first version demanded equal server_cmd and mem_cap and failed all six rows.)
TIER_CAP_G = {"sf1": 8, "sf10": 24}
MEM_KNOBS = ("shared_buffers", "effective_cache_size", "maintenance_work_mem", "work_mem")
_UNIT_MB = {"MB": 1, "GB": 1024}


def _opts(cmd):
    return dict(re.findall(r"-c\s+(\w+)=(\S+)", cmd or ""))


def _mb(text):
    m = re.fullmatch(r"(\d+)(MB|GB)", text or "")
    return int(m.group(1)) * _UNIT_MB[m.group(2)] if m else None


def tier_config_problems(row, ref, scale="sf10", ref_scale="sf1"):
    """What is wrong with the memory profile of a row against the reference row, as a list of sentences (empty: nothing). Plain function so a test can plant a wrong profile."""
    out = []
    want_cap = "%dg" % TIER_CAP_G[scale]
    if row.get("mem_cap") != want_cap:
        out.append("mem_cap=%r, the %s tier cap is %r" % (row.get("mem_cap"), scale, want_cap))
    ref_cap = "%dg" % TIER_CAP_G[ref_scale]
    if ref.get("mem_cap") != ref_cap:
        out.append("the %s reference row has mem_cap=%r, want %r" % (ref_scale, ref.get("mem_cap"), ref_cap))
    ratio = TIER_CAP_G[scale] / TIER_CAP_G[ref_scale]
    mine, theirs = _opts(row.get("server_cmd")), _opts(ref.get("server_cmd"))
    if not mine or not theirs:
        return out + ["server_cmd missing in the row or in the reference"]
    for key in sorted(set(mine) | set(theirs)):
        a, b = mine.get(key), theirs.get(key)
        if key in MEM_KNOBS:
            x, y = _mb(a), _mb(b)
            if x is None or y is None or abs(x - y * ratio) > 0.5:
                out.append("%s=%r, want the reference's %r times %g" % (key, a, b, ratio))
        elif a != b:
            out.append("%s=%r, the reference has %r" % (key, a, b))
    return out


def new_id(p):
    return "qPG%02d" % p


def run_id(label, rep, scale=None):
    c = CELLS[label]
    return "%s_%s_%s_%s_r%d%s" % (c["lane"], c["backend"], c["workload"], scale or c["scale"], rep, "_dstrict" if c["strict"] else "")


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


def classify(r, cap):
    """clean: a finished cell. capped: the cell ran into its cap (a valid result, reported as 'not making it'). fail: anything else (our fault or not: the owner decides)."""
    if not r:
        return "none"
    if r.get("engine_commit") != PIN9 or r.get("instrument") != "2026-11":
        return "foreign"
    err = str(r.get("error") or "")
    if r.get("rc") == 0 and not err:
        return "clean"
    if err == "timeout_after_%ds" % cap:
        return "capped"
    return "fail"


def rep_state(path):
    st = {}
    if os.path.exists(path):
        for line in open(path, errors="replace"):
            p = line.rstrip("\n").split("\t")
            if len(p) == 3:
                st[(p[0], p[1])] = p[2]
    return st


def cmd_plan(a):
    for p in (1, 2, 3):
        print("\t".join([str(p), SOURCES[p], new_id(p), ";".join(LABELS)]))
    return 0


def once(t, anchor, new, what):
    n = t.count(anchor)
    if n != 1:
        sys.exit("anchor for %s found %dx, expected 1: %r" % (what, n, anchor[:100]))
    return t.replace(anchor, new)


RUN_CELL = re.compile(r'^[ \t]*run_cell "([^"]+)" (\S+) (\S+) ("\$BE"|\S+) (\S+)', re.M)


def caps_of(t, label):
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
    src, dst, p, baked, sha, caprule = a[0], a[1], int(a[2]), a[3], a[4], a[5]
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        sys.exit("RERUN_SHA is not 40 hex: %r" % sha)
    old, nid = SOURCES[p], new_id(p)
    t0 = open(src).read()
    t = t0
    if re.findall(r"^PASS=(\d+) ", t, re.M) != [str(p)]:
        sys.exit("%s is not pass %d" % (src, p))
    for what, s in (("engine pin line", "SHA=%s\n" % SHA40), ("instrument", "export BENCH_INSTRUMENT=2026-11\n"),
                    ("cpuset", "export BENCH_CPUSET=0-11 BENCH_GRAPH_SOURCE=ldbc\n")):
        if t.count(s) != 1:
            sys.exit("source has %r %dx, expected 1" % (what, t.count(s)))
    if re.search(r"^[ \t]*CENSORED_AT\[", t, re.M):
        sys.exit("a CENSORED_AT seed line exists in the source: the rerun must not inherit a censoring")
    rule = json.load(open(caprule))["caps"]
    caps = []
    for lab in LABELS:
        c = CELLS[lab]
        hits = caps_of(t, lab)
        if len(hits) != 1:
            sys.exit("label %r has %d run_cell line(s) in %s, expected 1" % (lab, len(hits), src))
        b, sc, cap, w = hits[0]
        if (b, sc, w) != (c["backend"], c["scale"], c["workload"]) or cap != str(c["cap"]):
            sys.exit("label %r: source carries %s, expected backend %s scale %s workload %s cap %d (no cap substitution is allowed)" % (lab, hits[0], c["backend"], c["scale"], c["workload"], c["cap"]))
        rc = rule.get(c["rule"], {}).get("cap_s")
        if rc != c["cap"]:
            sys.exit("label %r: the cap rule (cap_rule_2610.json %s) gives %r, the source stage line gives %d: read the rule, do not guess" % (lab, c["rule"], rc, c["cap"]))
        caps.append("%s cap=%s (= cap_rule_2610.json %s)" % (lab, cap, c["rule"]))
    wait_re = re.compile(r'^while ! grep -qx "[^"]+ ALL-DONE" "\$S" 2>/dev/null; do sleep 300; done\nsay "\$ID: [^\n]* finished, taking the machine"\n', re.M)
    wait = wait_re.findall(t)
    if len(wait) != 1:
        sys.exit("predecessor wait found %dx, expected 1" % len(wait))
    if "BENCH_CPU_DMA_LATENCY_US" in t:
        sys.exit("the source already exports BENCH_CPU_DMA_LATENCY_US: review how it is set before deriving")
    extra = ("# PG+AGE SF10 RERUN (derived by stage-pgage-sf10.sh from %s, pass %d): only the two sf10 PG+AGE OLTP labels named in run_cell's filter run; caps, pins and checks are the source's.\n" % (old, p))
    extra += "export BENCH_CPU_DMA_LATENCY_US=${BENCH_CPU_DMA_LATENCY_US:-10}  # DECISIONS #234: the source stage got it from its launcher; the pgage driver has none; the kept rows ran at 10 us\n"
    extra += "exec < /dev/null   # the driver gives every stage ORDER.txt as stdin; a read here would eat the next items\n"
    t = once(t, "# %s. " % old, "# %s. " % nid, "header id")
    t = once(t, "ID=%s\n" % old, "ID=%s\n" % nid + extra, "ID")
    t = once(t, "REPO=$HOME/repos/humemai/arcadedb-embedded-python\n",
             "REPO=$HOME/comprerun-wt   # the worktree of the sf1 rerun at RERUN_SHA, never the live checkout (no git pull: a merge to main must not reach this stage)\n"
             "LIVE_REPO=$HOME/repos/humemai/arcadedb-embedded-python   # read only here: its dist/ holds the pinned wheel (gitignored, so not in a worktree)\n"
             "RERUN_SHA=%s\n" % sha, "REPO line")
    t = wait_re.sub("[ -e \"$HOME/%s\" ] || { say \"$ID NOSTART: no $HOME/%s (the owner's go for the PG+AGE sf10 rerun)\"; exit 0; }\n"
                    "say \"$ID: PG+AGE sf10 rerun stage, run by pgage_driver.sh\"\n" % (GO, GO), t, count=1)
    t = once(t, 'cd "$REPO" && git pull -q --ff-only || { say "$ID ABORT: pull"; exit 1; }\n',
             'cd "$REPO" || { say "$ID ABORT: no worktree $REPO"; exit 1; }\n'
             '[ "$(git -C "$REPO" rev-parse HEAD 2>/dev/null)" = "$RERUN_SHA" ] || { say "$ID ABORT: $REPO is not at RERUN_SHA $RERUN_SHA (no pull: the worktree is pinned)"; exit 1; }\n'
             '[ -z "$(git -C "$REPO" status --porcelain --untracked-files=no 2>/dev/null)" ] || { say "$ID ABORT: $REPO has tracked changes"; exit 1; }\n'
             'say "$ID: harness HEAD $(git -C "$REPO" rev-parse HEAD) in $REPO (a worktree, no pull)"\n', "pull line")
    t = once(t, 'W="$REPO/bindings/python/dist/', 'W="$LIVE_REPO/bindings/python/dist/', "wheel path")
    t = once(t, "REPS=5   # fixed at generation (make_2611_stages --reps)\n", "REPS=3   # PG+AGE sf10 rerun: n=3 (the source stage was generated at 5)\n", "REPS")
    t = once(t, "REPSTATE=$HOME/rep-state-2026-11-$PIN.tsv\n",
             "REPSTATE=$HOME/%s   # own file, never seeded: rep 1 really runs, reps 2 and 3 only after their own cell's rep 1 is clean; the live rep-state is not read or written\n" % REPSTATE_NAME, "REPSTATE")
    flt = "|".join('"%s"' % x for x in LABELS)
    t = once(t, "  local dur=${7:-}\n", "  local dur=${7:-}\n  case \"$label\" in " + flt + ") ;; *) return 0 ;; esac   # PG+AGE sf10 rerun: only the two cells this file names\n", "run_cell filter")
    t = once(t, "  local label=$1 scale=$2 cap=$3 be=$4 wl=$5 drv=$6 outdir=$7 orf=$8 oreps=$9 oenv=${10}\n",
             "  local label=$1 scale=$2 cap=$3 be=$4 wl=$5 drv=$6 outdir=$7 orf=$8 oreps=$9 oenv=${10}\n  case \"$label\" in \"\") ;; *) return 0 ;; esac   # PG+AGE sf10 rerun: no overlay\n",
             "run_overlay filter")
    t = once(t, 'RF="runs_page_${PIN}_2611.jsonl"   # land_stage.py pulls this exact name; the\n',
             'RF="runs_page_${PIN}_2611_pgagesf10.jsonl"   # ITS OWN rows file: land_round2.sh takes it as one more --rows FILE:PIN:SHA256; land_stage.py pulls runs_page_${PIN}_2611.jsonl and never this one. The old comment follows: the\n',
             "RF line")
    check = ('python3 -I "%s/pgage_helper.py" count "$R/results/$RF" "$PASS" "$REPSTATE" %s >> "$S" 2>&1 || '
             '{ say "$ID ABORT: a planned cell is neither clean nor capped at its own cap at rep $PASS in $RF (no finished line: the driver stops; capped is a result, anything else is not)"; exit 1; }\n') % (
                 baked, " ".join('"%s"' % x for x in LABELS))
    t = once(t, 'say "$ID finished"   # the EXIT trap writes the ALL-DONE marker\n', check + 'say "$ID finished"   # the EXIT trap writes the ALL-DONE marker\n', "row check before finished")

    def lines(x):
        return [l for l in x.splitlines() if re.match(r'[ \t]*run_cell "', l)]
    if lines(t) != lines(t0) or not lines(t):
        sys.exit("a run_cell line changed: no cap or argument may move")
    for s, n in (("git pull -q", 0), ("ID=%s\n" % nid, 1), ("RERUN_SHA=%s\n" % sha, 1), ("REPS=3 ", 1), ("-pgagesf10.tsv", 1),
                 ("exec < /dev/null", 1), ("export BENCH_CPU_DMA_LATENCY_US=", 1), ("BENCH_INSTRUMENT=2026-11\n", 1), ("SHA=%s\n" % SHA40, 1),
                 ("--timeout \"$cap\"", t0.count("--timeout \"$cap\"")), ("while ! grep -qx", 0), ("_2611_pgagesf10.jsonl", 1)):
        if t.count(s) != n:
            sys.exit("post-patch check: %r found %dx, expected %d" % (s, t.count(s), n))
    if dst != "-":
        open(dst + ".new", "w").write(t)
        os.chmod(dst + ".new", 0o755)
    print("%s: %s <- %s, %d cell(s); %s; predecessor wait on %s replaced by the go guard" % (dst + ".new" if dst != "-" else "(dry)", nid, old, len(LABELS), "; ".join(caps), wait[0].splitlines()[0][:60]))
    return 0


def cmd_count(a):
    path, p, repstate, labs = a[0], int(a[1]), a[2], a[3:]
    rs, st, bad = rows(path), rep_state(repstate), 0
    for lab in labs:
        cap = CELLS[lab]["cap"]
        if p > 1 and st.get((lab, "1")) != "ok":
            print("CELL skip %s rep %d: its rep 1 is not clean (rep 1 first), so this rep did not run by design" % (lab, p))
            continue
        r = pick(rs, run_id(lab, p))
        k = classify(r, cap)
        if k == "clean":
            print("CELL ok     %s rep %d: clean headline row (rc 0, no error, engine_commit %s)" % (lab, p, PIN9))
        elif k == "capped":
            print("CELL CAPPED %s rep %d: timeout_after_%ds is a valid result (reported as 'not making it'); reps after a capped rep 1 do not run" % (lab, p, cap))
        else:
            print("CELL FAIL   %s rep %d: %s" % (lab, p, "no row %s in %s" % (run_id(lab, p), os.path.basename(path)) if not r else
                  "row %s rc=%r error=%r engine_commit=%r instrument=%r (class %s)" % (r.get("run_id"), r.get("rc"), r.get("error"), r.get("engine_commit"), r.get("instrument"), k)))
            bad += 1
    return 4 if bad else 0


def load_env(resdir, r):
    mf = os.path.join(resdir, "manifest-%s.json" % (r or {}).get("manifest"))
    if not r or not os.path.exists(mf):
        return None, mf
    return json.load(open(mf)).get("runner_env", {}), mf


def cmd_verify(a):
    res, sf1_path, repstate = a[0], a[1], a[2]
    new, sf1, st, bad = rows(os.path.join(res, RFILE)), rows(sf1_path), rep_state(repstate), 0
    stray = [r.get("run_id") for r in new if not re.fullmatch(r"l2_pgage_graph_oltp_sf10_r[123](_dstrict)?", str(r.get("run_id", "")))]
    if stray:
        print("PROBLEM rows in %s that are not the two sf10 cells: %s" % (RFILE, stray))
        bad += 1
    for lab in LABELS:
        cap, rep1 = CELLS[lab]["cap"], None
        ref = pick(sf1, run_id(lab, 1, "sf1"))
        for p in (1, 2, 3):
            r = pick(new, run_id(lab, p))
            k = classify(r, cap)
            if p == 1:
                rep1 = k
            if p > 1 and rep1 != "clean":
                if r:
                    print("NOTE %s rep %d: a row exists although rep 1 was %s (the gate should have stopped it)" % (lab, p, rep1))
                else:
                    print("OK   %s rep %d: not run, rep 1 was %s (rep 1 first), a valid end" % (lab, p, rep1))
                continue
            if k not in ("clean", "capped"):
                print("FAIL %s rep %d: %s" % (lab, p, "no row" if not r else "class %s: rc=%r error=%r engine_commit=%r instrument=%r" % (k, r.get("rc"), r.get("error"), r.get("engine_commit"), r.get("instrument"))))
                bad += 1
                continue
            problems = []
            if r.get("cpu_dma_latency_us") != 10 or r.get("cpuset") != "0-11" or r.get("bench_host") != "mini":
                problems.append("row dma=%r cpuset=%r host=%r" % (r.get("cpu_dma_latency_us"), r.get("cpuset"), r.get("bench_host")))
            if r.get("scale") != "sf10" or ("graph_source" in r and "sf10" not in str(r.get("graph_source"))):
                problems.append("scale=%r graph_source=%r, want sf10" % (r.get("scale"), r.get("graph_source")))
            env, mf = load_env(res, r)
            if env is None:
                problems.append("manifest %s missing" % mf)
            else:
                problems += ["%s=%r, want %r" % (key, env.get(key), v) for key, v in ENV_WANT.items() if env.get(key) != v]
                problems += ["%s missing" % key for key in ("BENCH_PRECELL_GATE_MAX_C", "BENCH_PRECELL_GATE_OK") if key not in env]
                kenv, _m = load_env(res, ref)
                if kenv:
                    problems += ["%s=%r, the sf1 rerun row's manifest has %r" % (key, env.get(key), kenv.get(key)) for key in ENV_SAME_AS_SF1 if env.get(key) != kenv.get(key)]
                else:
                    print("  note: no sf1 rerun manifest to compare for %s" % lab)
            if ref:
                problems += ["%s=%r, the sf1 rerun row has %r" % (key, r.get(key), ref.get(key)) for key in CONFIG_SAME_AS_SF1 if key in ref and r.get(key) != ref.get(key)]
                problems += tier_config_problems(r, ref)
            if k == "clean":
                what = "clean, ts %s" % r.get("ts_utc")
            else:
                what = "CAPPED at %d s (a valid result: not making it), ts %s" % (cap, r.get("ts_utc"))
            print("%s %s rep %d: %s, image %s (sf1 rerun image %s)%s" % ("OK  " if not problems else "FAIL", lab, p, what, str(r.get("server_image"))[:19],
                  str((ref or {}).get("server_image"))[:19], "" if not problems else "; " + "; ".join(problems)))
            bad += 1 if problems else 0
        c1 = st.get((lab, "1"))
        print("  rep-state %s rep 1: %s" % (lab, c1))
    print("verify rows: %s" % ("OK" if not bad else "%d PROBLEM(s)" % bad))
    return 1 if bad else 0


def hours():
    caps = [CELLS[l]["cap"] for l in LABELS]
    per_rep = sum(caps)
    a = per_rep + len(caps) * GATE_CAP_S + STAGE_ALLOWANCE_S
    b = 3 * per_rep + 3 * len(caps) * GATE_CAP_S + 3 * STAGE_ALLOWANCE_S
    return {"caps": dict((l, CELLS[l]["cap"]) for l in LABELS), "per_rep": per_rep, "a": a, "b": b, "deadman_h": int(math.ceil(b / 3600.0)) + 1}


def cmd_hours(a):
    h = hours()
    md = "--markdown" in a
    ln = []
    for l in LABELS:
        ln.append("%s | cap %d s = %.2f h" % (l, h["caps"][l], h["caps"][l] / 3600.0))
    ln.append("both cells, one rep, both at their cap | %d s = %.2f h" % (h["per_rep"], h["per_rep"] / 3600.0))
    ln.append("worst case A: each rep 1 hits its cap, so reps 2 and 3 never run (rep gate); caps + 2 temperature gates (%d s each, the gate's own cap) + 1 stage allowance (%d s) | %d s = %.2f h" % (GATE_CAP_S, STAGE_ALLOWANCE_S, h["a"], h["a"] / 3600.0))
    ln.append("absolute bound B: every rep of both cells runs to its cap (rep 1 just under it, reps 2 and 3 on it); 3 x caps + 6 gates + 3 stage allowances | %d s = %.2f h" % (h["b"], h["b"] / 3600.0))
    ln.append("dead-man (PGAGE_MAX_HOURS): ceil(B) + 1 | %d h" % h["deadman_h"])
    if md:
        print("| What | Hours |\n|---|---|")
        for x in ln:
            w, v = x.rsplit(" | ", 1)
            print("| %s | %s |" % (w, v))
    else:
        for x in ln:
            print(x.replace(" | ", ": "))
    return 0


ALLOWED_REMOVED = [r'^# qC\d+\. ', r'^ID=qC\d+$', r'^REPO=\$HOME/repos/humemai/arcadedb-embedded-python$',
                   r'^while ! grep -qx "[^"]+ ALL-DONE" "\$S" 2>/dev/null; do sleep 300; done$', r'^say "\$ID: [^"]* finished, taking the machine"$',
                   r'^cd "\$REPO" && git pull -q --ff-only \|\| \{ say "\$ID ABORT: pull"; exit 1; \}$', r'^W="\$REPO/bindings/python/dist/',
                   r'^REPS=5 ', r'^REPSTATE=\$HOME/rep-state-2026-11-\$PIN\.tsv$', r'^RF="runs_page_\$\{PIN\}_2611\.jsonl" ']
ALLOWED_ADDED = [r'^# qPG\d+\. ', r'^ID=qPG\d+$', r'^# PG\+AGE SF10 RERUN ', r'^export BENCH_CPU_DMA_LATENCY_US=\$\{BENCH_CPU_DMA_LATENCY_US:-10\}', r'^exec < /dev/null ',
                 r'^REPO=\$HOME/comprerun-wt ', r'^LIVE_REPO=', r'^RERUN_SHA=[0-9a-f]{40}$', r'^\[ -e "\$HOME/PGAGESF10\.go" \] \|\| ', r'^say "\$ID: PG\+AGE sf10 rerun stage',
                 r'^cd "\$REPO" \|\| \{ say "\$ID ABORT: no worktree', r'^\[ "\$\(git -C "\$REPO" rev-parse HEAD', r'^\[ -z "\$\(git -C "\$REPO" status', r'^say "\$ID: harness HEAD ',
                 r'^W="\$LIVE_REPO/bindings/python/dist/', r'^REPS=3 ', r'^REPSTATE=\$HOME/rep-state-2026-11-e85469273-pgagesf10\.tsv ',
                 r'^  case "\$label" in ', r'^python3 -I "[^"]+/pgage_helper\.py" count ', r'^RF="runs_page_\$\{PIN\}_2611_pgagesf10\.jsonl" ']


def cmd_static(a):
    gen, stages, sha = a[0], a[1], a[2]
    bad = 0
    for p in (1, 2, 3):
        old, nid = SOURCES[p], new_id(p)
        sp, dp = os.path.join(stages, old + ".sh"), os.path.join(gen, nid + ".sh")
        if not (os.path.exists(sp) and os.path.exists(dp)):
            print("STATIC FAIL %s: missing %s or %s" % (nid, sp, dp))
            bad += 1
            continue
        s, d = open(sp).read().splitlines(), open(dp).read().splitlines()
        problems = []
        for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, s, d, autojunk=False).get_opcodes():
            for x in s[i1:i2] if tag in ("replace", "delete") else []:
                if not any(re.search(rx, x) for rx in ALLOWED_REMOVED):
                    problems.append("removed line not allowed: %r" % x[:110])
            for x in d[j1:j2] if tag in ("replace", "insert") else []:
                if not any(re.search(rx, x) for rx in ALLOWED_ADDED):
                    problems.append("added line not allowed: %r" % x[:110])
        rc = lambda ls: [l for l in ls if re.match(r'[ \t]*run_cell "', l)]
        if rc(s) != rc(d) or not rc(s):
            problems.append("run_cell lines differ from the source")
        if "RERUN_SHA=%s" % sha not in d:
            problems.append("RERUN_SHA line is not %s" % sha)
        for lab in LABELS:
            c = CELLS[lab]
            hits = caps_of("\n".join(d) + "\n", lab)
            if len(hits) != 1 or hits[0][2] != str(c["cap"]):
                problems.append("cap of %r in the derived stage is %r, want %d" % (lab, hits, c["cap"]))
        if hashlib_sha(sp) != SRC_SHA[old]:
            problems.append("source %s sha256 differs from the table (a regenerated stage is a different input)" % old)
        print("STATIC %s %s <- %s (%d removed/added line problem(s))" % ("OK  " if not problems else "FAIL", nid, old, len(problems)))
        for x in problems:
            print("   " + x)
        bad += 1 if problems else 0
    return 1 if bad else 0


def hashlib_sha(path):
    import hashlib
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


if __name__ == "__main__":
    cmds = {"plan": cmd_plan, "patch": cmd_patch, "count": cmd_count, "verify": cmd_verify, "hours": cmd_hours, "static": cmd_static}
    if len(sys.argv) < 2 or sys.argv[1] not in cmds:
        sys.exit(__doc__)
    sys.exit(cmds[sys.argv[1]](sys.argv[2:]))
