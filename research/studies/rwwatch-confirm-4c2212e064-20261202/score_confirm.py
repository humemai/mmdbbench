"""score_confirm.py STUDY_DIR OUT_DIR: score the stage folders run_ab.sh wrote (REMOVE WHEN: the 26.12.1 regression triage is closed).

The scoring of ../rwrange-bisect-20261201/score_bisect.py unchanged (ab.py per figure with the laptop noise file, score.py's classes). Added: the
primary figure of each stage, OUT_DIR/gate.txt (stage and class of the primary figure, read by run_ab.sh), and the verdicts of README.md, whose
rules are fixed here before any run. SUMMARY.md starts with the verdicts."""

import glob
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys

study, out = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
repros = os.path.dirname(study)
AJ = os.path.join(repros, "regression-sweep-66e6cadca0-20261021", "ab_jsonl.py")
AB = os.path.join(repros, "..", "tools", "ab.py")
NOISE = os.path.expanduser("~/build-scratch/laptop_noise.jsonl")
spec = importlib.util.spec_from_file_location("sweep_score", os.path.join(repros, "regression-sweep-1527488fb5-laptop-20261201-full", "score.py"))
sweep = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sweep)
py = [sys.executable, "-I"]


def rows(name):
    with open(os.path.join(study, name)) as fh:
        return [ln.rstrip("\n").split("\t") for ln in fh if ln.strip() and not ln.startswith("#")]


commit = {r[0]: r[1][:10] for r in rows("arms.tsv")}
flags = {r[0]: r[3] for r in rows("arms.tsv")}


def finished(d, arm):
    return {int(p.split(".")[-2]) for p in glob.glob(os.path.join(d, f"{arm}.*.meta")) if os.path.exists(p[:-5] + ".txt")}


def score_pair(d, test, ref, keyre, cols):
    pd = os.path.join(d, "pair")
    rounds = sorted(finished(d, test) & finished(d, ref))
    # a stage whose rounds did not change keeps its figures: ab.py reads the whole noise file (hundreds of MB) once per figure, and this runs
    # after every stage and top-up over every stage done so far
    cache, key = os.path.join(d, "scored.json"), [ref, test, keyre, cols, rounds]
    try:
        with open(cache) as fh:
            old = json.load(fh)
        if old["key"] == key:
            return len(rounds), old["figs"]
    except (OSError, ValueError, KeyError):
        pass
    shutil.rmtree(pd, ignore_errors=True)
    os.makedirs(pd)
    for k in rounds:
        for arm, side in ((ref, "old"), (test, "new")):
            for ext in ("txt", "meta", "raw"):
                src = os.path.join(d, f"{arm}.{k}.{ext}")
                if os.path.exists(src):
                    os.symlink(src, os.path.join(pd, f"{side}.{k}.{ext}"))
    env = dict(os.environ)
    env.pop("AB_COLS", None)
    if cols == "1":
        env["AB_COLS"] = "1"
    subprocess.run(py + [AJ, pd], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    log = os.path.join(pd, "ab-verdicts.log")
    with open(log, "w") as fh:
        keys = os.path.join(pd, "jsonl", "keys.txt")
        if os.path.exists(keys):
            for line in open(keys):
                i, key = line.rstrip("\n").split("\t", 1)
                if not re.search(keyre, key):
                    continue
                fh.write(f"== {key}\n")
                fh.flush()
                subprocess.run(py + [AB, os.path.join(pd, "jsonl", f"{i}.jsonl"), "--noise", NOISE], stdout=fh, stderr=subprocess.STDOUT, check=False)
    figs = sweep.parse(log)
    for f in figs:
        f["cls"] = sweep.classify(f)
    if figs:
        with open(cache + ".new", "w") as fh:
            json.dump({"key": key, "figs": figs}, fh, default=str)
        os.replace(cache + ".new", cache)
    return len(rounds), figs


ANS = re.compile(r"answer \S+|check \S+ \S+|\d+ counted|answers ok|differs \S+|CHECK ok")


def answers(d, arm):
    seen = {}
    for p in glob.glob(os.path.join(d, f"{arm}.*.txt")):
        for ln in open(p, errors="replace"):
            parts = ANS.findall(ln)
            if parts and (ln.startswith("RESULT") or ln.startswith("CHECK") or "answer" in ln):
                name = re.sub(r"\s+", " ", re.split(r" median | p50 | in p50", ln)[0]).strip()
                name = re.sub(r"\d+(\.\d+)?", "<N>", name) if ln.startswith("CHECK") else name
                seen.setdefault(name, set()).add(" ".join(parts))
    return seen


def fmt(f):
    if f.get("ratio") is None:
        return f"no ratio (n={f['n']}) {f['cls']}"
    return f"{f['ratio']:.3f} [{f['lo']:.3f}, {f['hi']:.3f}] n={f['n']} {f['cls']}"


report = {"study": os.path.basename(study), "stages": {}}
md = [f"# {os.path.basename(study)}: results", "",
      "Each stage is one pair; ratio = test / ref on lower-is-better figures (above 1 = test slower), with ab.py's 95% interval and the number of clean "
      "pairs. Classes as the sweep's score.py (REGRESSION needs >= 10 clean pairs, CI lower bound above 1 and ratio >= 1.05).", ""]
for st in rows("stages.tsv"):
    stage, jdk, keyre, cols, ref, test = st[0], st[4], st[12], st[13], st[14], st[15]
    d = os.path.join(out, f"{stage}-jdk{jdk}")
    if not os.path.isdir(d) or not finished(d, ref) or not finished(d, test):
        continue
    n, figs = score_pair(d, test, ref, keyre, cols)
    keyed = [f["n"] for f in figs]
    with open(os.path.join(d, "minclean.txt"), "w") as fh:
        fh.write(f"{min(keyed) if keyed else 0}\n")
    ar, at = answers(d, ref), answers(d, test)
    bad = [f"- `{k}`: {ref} {sorted(ar.get(k, ()))}; {test} {sorted(at.get(k, ()))}" for k in sorted(set(ar) | set(at))
           if ar.get(k) != at.get(k) or len(ar.get(k, ())) > 1]
    md += [f"## {stage} jdk{jdk}: {test} `{commit[test]}`{'' if flags[test] == '-' else ' ' + flags[test]} against {ref} `{commit[ref]}`"
           f"{'' if flags[ref] == '-' else ' ' + flags[ref]}", "",
           f"Rounds with both arms: {n} (round 0 is dropped by ab.py). Answers: "
           + ("identical between the arms on every answer-bearing line" if not bad else "DIFFER (read before any timing)"), ""] + bad + [""]
    md += ["| figure | ratio [95% CI] n class |", "|---|---|"] + [f"| `{f['name'][:150]}` | {fmt(f)} |" for f in figs] + [""]
    report["stages"][f"{stage}-jdk{jdk}"] = {"ref": ref, "test": test, "rounds": n, "answers_differ": bad, "figures": figs}
PRIMARY = {"v": "RESULT vector search warm", "s": "RESULT scan filter count warm"}


def figure(stage, jdk, start, index=None):
    st = report["stages"].get(f"{stage}-jdk{jdk}")
    if st is None:
        return None
    for f in st["figures"]:
        name = f["name"].lstrip("('\"")
        if name.startswith(start) and (index is None or name.rstrip(")").rsplit("', ", 1)[1].startswith(f"{index},")):
            return f
    return None


def done(f):
    return f is not None and f.get("ratio") is not None and f["cls"] != "WEAK"


def reg(f):
    return done(f) and f["cls"] == "REGRESSION"


def below(f):
    return done(f) and f["ratio"] < 1.05


def aa_ok(f):
    return done(f) and 0.97 <= f["ratio"] <= 1.03


gate, rows_md, verdicts = [], [], []
for st in rows("stages.tsv"):
    stage, jdk = st[0], st[4]
    pre = stage.split("-")[0]
    if pre in PRIMARY:
        f = figure(stage, jdk, PRIMARY[pre])
        if f is not None:
            gate.append(f"{stage} {f['cls']}")
            early = figure(stage, jdk, PRIMARY[pre].replace("warm", "early"))
            rows_md.append(f"| {stage} | {st[15]} / {st[14]} | {'-' if early is None else fmt(early)} | {fmt(f)} |")

vt = figure("v-total", "25", PRIMARY["v"])
vaa, vfl, vra = (figure(s, "25", PRIMARY["v"]) for s in ("v-aa", "v-flat", "v-range"))
if vt is None:
    v = "NOT RUN"
elif below(vt):
    v = "DROPPED: the gap does not survive the warm-up"
elif not reg(vt):
    v = "NOT DECIDED (v-total is neither a REGRESSION nor below 1.05 with enough pairs)"
elif not done(vaa):
    v = "NOT DECIDED (A/A control missing or weak)"
elif not aa_ok(vaa):
    v = "INVALID: the A/A control is outside 0.97 to 1.03"
elif below(vfl):
    v = "NOT A FINDING: gone when both builds make a flat graph, so it is the hierarchy default change (#12616)"
elif reg(vfl):
    v = "CONFIRMED: new regression with flat graphs on both builds"
    v += "; part of it is in 1527488fb5..4c2212e064" if reg(vra) else "; not shown inside 1527488fb5..4c2212e064"
else:
    v = "NOT DECIDED (the flat-graph stage does not settle the attribution)"
verdicts.append(("vector search warm p50", v))

st_, saa = figure("s-total", "25", PRIMARY["s"]), figure("s-aa", "25", PRIMARY["s"])
if st_ is None:
    v = "NOT RUN"
elif below(st_):
    v = "DROPPED: the gap does not survive the warm-up"
elif not reg(st_):
    v = "NOT DECIDED (s-total is neither a REGRESSION nor below 1.05 with enough pairs)"
elif not done(saa):
    v = "NOT DECIDED (A/A control missing or weak)"
elif not aa_ok(saa):
    v = "INVALID: the A/A control is outside 0.97 to 1.03"
else:
    v = "CONFIRMED: new regression"
verdicts.append(("SQL filter count (scan) warm p50", v))

# q7 view = the second "(view)" line of the program (#1); value 0 = median, 1 = min. Rules of the follow-up (OUT=l2), written before it ran:
# l-rep (A, B, JDK 21, a second run of l-total) and l-aa (A, A2) decide; l-j25 and l-range only place it.
def q7(stage, jdk, value):
    st = report["stages"].get(f"{stage}-jdk{jdk}", {})
    return next((f for f in st.get("figures", []) if "#1', " in f["name"] and f["name"].split("#1', ")[1].split(",")[0] == value), None)


med, mn = q7("l-total", "21", "0"), q7("l-total", "21", "1")
rmed, raa = q7("l-rep", "21", "0"), q7("l-aa", "21", "0")
jmed, rng = q7("l-j25", "25", "0"), q7("l-range", "21", "0")
first = rmed if rmed is not None else med
if first is None:
    v = "NOT RUN"
elif below(first):
    v = "DROPPED: the q7 view median is under 1.05"
elif not reg(first):
    v = "NOT DECIDED (the q7 view median is neither a REGRESSION nor below 1.05 with enough pairs)"
elif not done(raa):
    v = "NOT DECIDED (A/A control missing or weak)"
elif not aa_ok(raa):
    v = "INVALID: the A/A control is outside 0.97 to 1.03"
elif rmed is None or not reg(med):
    v = "NOT DECIDED (needs the replication to agree with l-total)"
else:
    v = "CONFIRMED on JDK 21 (l-total and the replication l-rep both REGRESSION, A/A good)"
    v += "; also on JDK 25" if reg(jmed) else "; not on JDK 25" if done(jmed) else "; JDK 25 not decided"
    v += "; part of it is in 1527488fb5..4c2212e064" if reg(rng) else "; not shown inside 1527488fb5..4c2212e064" if done(rng) else ""
v += "".join(f" [{n}: {fmt(f)}]" for n, f in (("l-total", med), ("l-rep", rmed), ("l-aa", raa), ("l-j25", jmed), ("l-range", rng)) if f is not None)
verdicts.append(("lsqbq4q7 q7 view median", v))

with open(os.path.join(out, "gate.txt"), "w") as fh:
    fh.write("\n".join(gate) + "\n")
head = ["## Verdicts (rules fixed before the run)", ""] + [f"- {n}: {v}" for n, v in verdicts] + [""]
head += ["| stage | B side / A side | early (the sweep window) | after the warm-up |", "|---|---|---|---|"] + rows_md + [""]
md[4:4] = head
report["verdicts"] = verdicts
with open(os.path.join(out, "SUMMARY.md.new"), "w") as fh:
    fh.write("\n".join(md) + "\n")
os.replace(os.path.join(out, "SUMMARY.md.new"), os.path.join(out, "SUMMARY.md"))
with open(os.path.join(out, "score.json"), "w") as fh:
    json.dump(report, fh, indent=1, default=str)
print(f"scored {len(report['stages'])} stage(s): {os.path.join(out, 'SUMMARY.md')}")
