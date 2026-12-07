#!/usr/bin/env python3
"""score.py: the last step of a regression-watch study (REMOVE WHEN: regression-watch is retired).
  score.py minclean ab-verdicts.log        smallest "clean pairs" over the figures in the log (0 when none)
  score.py score STUDY_DIR [OUT_DIR]       SUMMARY.md, the inbox event, the top-up, the last swept SHA (all idempotent)
A figure is REGRESSION only with >= 10 clean pairs, no collision, CI above 1 (lower bound > 1) and median ratio B/A >= 1.05 (ratio above 1 = B, the newer build, is slower);
IMPROVED is the mirror image; FLAT = >= 10 clean pairs, none of those; WEAK = < 10 clean pairs, a COLLISION / VERDICT: WEAK line, or no data. WEAK is never reported as a regression: one top-up
(TOPUP=10 more rounds, a second queue line at the head of the queue) and, if it stays weak, an inbox event 'regression-<sha10>-weak'. The last swept SHA advances only when no figure is WEAK."""
import json, os, re, sys, time

MIN_PAIRS, MIN_RATIO = 10, 1.05
HERE = os.path.dirname(os.path.abspath(__file__))


def parse(log):
    figs, cur = [], None
    try:
        lines = open(log, errors="replace").read().splitlines()
    except OSError:
        return figs
    for l in lines:
        if l.startswith("== "):
            cur = {"name": l[3:], "n": 0, "ratio": None, "lo": None, "hi": None, "weak": False}
            figs.append(cur)
        elif cur is not None:
            m = re.match(r"clean pairs (\d+)", l)
            if m:
                cur["n"] = int(m.group(1))
            m = re.match(r"median ratio B vs A ([\d.]+)\s+95% CI \[([\d.]+), ([\d.]+)\]", l)
            if m:
                cur["ratio"], cur["lo"], cur["hi"] = float(m.group(1)), float(m.group(2)), float(m.group(3))
            if l.startswith("COLLISION:") or l.startswith("VERDICT: WEAK"):
                cur["weak"] = True
    return figs


def classify(f):
    if f["n"] < MIN_PAIRS or f["weak"] or f["ratio"] is None:
        return "WEAK"
    if f["lo"] > 1.0 and f["ratio"] >= MIN_RATIO:
        return "REGRESSION"
    if f["hi"] < 1.0 and f["ratio"] <= 1 / MIN_RATIO:
        return "IMPROVED"
    return "FLAT"


def readenv(path):
    d = {}
    for l in open(path):
        m = re.match(r"([A-Z_]+)=(.*)$", l.strip())
        if m:
            d[m.group(1)] = m.group(2).strip("'\"")
    return d


def rows(study, mode):
    for l in open(os.path.join(study, "figures.tsv")):
        if not l.strip() or l.startswith("#"):
            continue
        c = l.rstrip("\n").split("\t")
        if c[1] in ("both", mode):
            yield c


def main(argv):
    if argv[0] == "minclean":
        figs = parse(argv[1])
        print(min((f["n"] for f in figs), default=0))
        return 0
    study = os.path.abspath(argv[1]); out = os.path.abspath(argv[2]) if len(argv) > 2 else os.path.join(study, "ab")
    # a confirmation or rerun folder (OUT other than ab): its own SUMMARY/score files and event keys, no top-up, no swept advance
    # (2026-10-30: the JDK 21 confirmation OUT=ab-jdk21 overwrote the sweep's SUMMARY.md and raised a false WEAK event)
    tag = "" if os.path.basename(out) == "ab" else "-" + os.path.basename(out)
    env = readenv(os.path.join(study, "sweep.env"))
    arm = os.path.join(study, f"arm-{os.path.basename(out)}.env")  # 2026-12-01, this kit only: an extra arm names its own A and B
    if os.path.exists(arm):
        env.update(readenv(arm))
    mode = env["MODE"]; a10, b10 = env["A_SHA"], env["B_SHA"]
    only = [s for s in os.environ.get("SETS", "").split(",") if s]
    allf = []
    for c in rows(study, mode):
        if only and c[0] not in only:
            continue
        for jdk in (os.environ.get("JDKS_OVERRIDE") or c[2]).split(","):
            figs = parse(os.path.join(out, f"{c[0]}-jdk{jdk}", "ab-verdicts.log"))
            if not figs:
                allf.append({"set": f"{c[0]} jdk{jdk}", "name": "(no data)", "n": 0, "ratio": None, "lo": None, "hi": None, "cls": "WEAK"})
            for f in figs:
                f["set"] = f"{c[0]} jdk{jdk}"; f["cls"] = classify(f); allf.append(f)
    by = lambda k: [f for f in allf if f["cls"] == k]
    reg, imp, weak, flat = by("REGRESSION"), by("IMPROVED"), by("WEAK"), by("FLAT")
    fmt = lambda f: f"{f['set']}: {f['name'][:110]} ratio {f['ratio']:.3f} [{f['lo']:.3f}, {f['hi']:.3f}] ({f['n']} clean pairs)" if f["ratio"] is not None else f"{f['set']}: {f['name'][:110]} ({f['n']} clean pairs)"
    trig = ""
    try:
        trig = open(os.path.join(study, "TRIGGER.txt")).read().strip()
    except OSError:
        pass
    now = time.strftime("%F %T")
    s = [f"# Regression watch {mode} sweep{tag and ' (' + tag[1:] + ')'}: {a10} (A) against {b10} (B)", "",
         f"Scored {now}. Ratio is B/A on every figure (all are lower-is-better): above 1, the newer upstream build is slower. A figure is a REGRESSION only with >= {MIN_PAIRS} clean pairs, no collision, a 95% CI above 1 and a median ratio >= {MIN_RATIO}; fewer pairs or a collision is WEAK (rerun, never a finding).", "",
         f"{len(allf)} figures: {len(reg)} REGRESSION, {len(imp)} IMPROVED, {len(flat)} FLAT, {len(weak)} WEAK.", ""]
    for title, lst in (("Regressions", reg), ("Improved", imp), ("Weak (rerun)", weak)):
        s.append(f"## {title}")
        s += [f"- {fmt(f)}" for f in lst] or ["- none"]
        s.append("")
    s += ["## Flat", f"{len(flat)} figures: CI inside 1 or ratio under {MIN_RATIO}.", "", "## Trigger", trig or "(none recorded)", ""]
    open(os.path.join(study, f"SUMMARY{tag}.md"), "w").write("\n".join(s))
    sys.path.insert(0, os.path.join(HERE, "..", "..", "tools"))
    import regression_watch as rw
    ev = {}
    if reg:
        key = f"regression-{b10}{tag}"
        line = f"REGRESSION WATCH {a10}..{b10} ({mode}): {len(reg)} reportable slower figure(s): " + "; ".join(fmt(f) for f in reg[:6]) + f". Study {os.path.basename(study)} (SUMMARY{tag}.md). Rerun/verify before filing."
        ev[key] = rw.inbox_add(key, line)
    topup_used = os.path.exists(os.path.join(study, "TOPUP.used"))
    if weak and not tag and not topup_used:
        open(os.path.join(study, "TOPUP.used"), "w").write(now + "\n")
        rw.queue_topup(env, os.path.basename(study))
        ev["topup"] = True
    elif weak:
        key = f"regression-{b10}{tag}-weak"
        ev[key] = rw.inbox_add(key, f"REGRESSION WATCH {a10}..{b10} ({mode}) stayed WEAK after a top-up: {len(weak)} figure(s) short of {MIN_PAIRS} clean pairs or collided (not a regression; rerun on mini or at night): " + "; ".join(fmt(f) for f in weak[:4]) + f". Study {os.path.basename(study)}.")
    if not weak and not tag:
        rw.advance_swept(env)
    json.dump({"scored": now, "reg": len(reg), "improved": len(imp), "flat": len(flat), "weak": len(weak), "events": ev, "advanced": not weak and not tag}, open(os.path.join(study, f"score{tag}.json"), "w"))
    print(f"score: {len(reg)} regression, {len(imp)} improved, {len(flat)} flat, {len(weak)} weak; events {ev}; last swept {'advanced' if not weak and not tag else 'kept'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
