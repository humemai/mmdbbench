"""score_bisect.py STUDY_DIR OUT_DIR: score the stage folders run_ab.sh wrote (REMOVE WHEN: the 26.12.1 regression triage is closed).

Every stage OUT_DIR/<stage>-jdk<J> is one pair, test against ref (stages.tsv). As the sweep's run_ab.sh analyse(): a folder pair/ of links
old.K.* -> <ref>.K.*, new.K.* -> <test>.K.* for the rounds both arms finished, ab_jsonl.py (AB_COLS per stages.tsv), tools/ab.py --noise
(the laptop A/A noise file) per figure key matching the key regex, then score.py's parse() and classify() (REGRESSION: >= 10 clean pairs,
CI lower bound above 1, median ratio >= 1.05; IMPROVED the mirror; FLAT; WEAK). Writes <stage>/minclean.txt (smallest clean-pair count of
the keyed figures, for run_ab.sh's top-up), OUT_DIR/SUMMARY.md and OUT_DIR/score.json, and compares the answer-bearing parts of every RESULT
line between the two arms."""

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
    shutil.rmtree(pd, ignore_errors=True)
    os.makedirs(pd)
    rounds = sorted(finished(d, test) & finished(d, ref))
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
with open(os.path.join(out, "SUMMARY.md.new"), "w") as fh:
    fh.write("\n".join(md) + "\n")
os.replace(os.path.join(out, "SUMMARY.md.new"), os.path.join(out, "SUMMARY.md"))
with open(os.path.join(out, "score.json"), "w") as fh:
    json.dump(report, fh, indent=1, default=str)
print(f"scored {len(report['stages'])} stage(s): {os.path.join(out, 'SUMMARY.md')}")
