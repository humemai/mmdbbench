"""score_bisect.py STUDY_DIR OUT_DIR: score the stage folders run_ab.sh wrote (REMOVE WHEN: the 26.12.1 regression triage is closed).

Every stage OUT_DIR/<stage>-jdk<J> is one pair, test against ref (stages.tsv). As the sweep's run_ab.sh analyse(): a folder pair/ of links
old.K.* -> <ref>.K.*, new.K.* -> <test>.K.* for the rounds both arms finished, ab_jsonl.py (AB_COLS per stages.tsv), tools/ab.py --noise
(the laptop A/A noise file) per figure key matching the key regex, then score.py's parse() and classify() (REGRESSION: >= 10 clean pairs,
CI lower bound above 1, median ratio >= 1.05; IMPROVED the mirror; FLAT; WEAK). Writes <stage>/minclean.txt (smallest clean-pair count of
the keyed figures, for run_ab.sh's top-up), OUT_DIR/SUMMARY.md and OUT_DIR/score.json, and compares the answer-bearing parts of every RESULT
line between the two arms.

rwrange-bisect-20261201 copy of ../rwbisect-1527488fb5-20261201/score_bisect.py, changed in nothing of the scoring: a stage whose finished rounds
did not change is not re-scored (<stage>/scored.json), and SUMMARY.md starts with the long-warm table and its verdict (stage w0) and a table of
the studied figures per bisect stage."""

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
# where the steps are: the figures under study (and the two controls of README.md), one column per stage scored; the product is the chain A..B
WHERE = [("min(a) WHERE a > N", "RESULT min(a) WHERE a >"), ("max(a) WHERE a < N", "RESULT max(a) WHERE a <"),
         ("ORDER BY LIMIT, a AS c", "RESULT SQL ORDER BY a LIMIT"), ("ORDER BY LIMIT, a", "RESULT SQL a ORDER BY a LIMIT"),
         ("Cypher max(a) WHERE a < N", "RESULT Cypher max(a) WHERE a <"), ("Cypher min(a) WHERE a > N", "RESULT Cypher min(a) WHERE a >"),
         ("control: Cypher count WHERE a < N", "RESULT Cypher count WHERE a <"), ("control: SQL min(a), no predicate", "RESULT min(a) index")]
# the long-warm stage (w0, A against B): the same statements early and after the warm-up, and the answer to "is the bisect worth running"
RANGE = ("min(a) WHERE a > N", "max(a) WHERE a < N", "ORDER BY LIMIT, a AS c", "ORDER BY LIMIT, a", "Cypher max(a) WHERE a < N")
TWINS = [("Cypher min(a) WHERE a > N", "RESULT Cypher min(a) WHERE a >"), ("no predicate: SQL min(a)", "RESULT min(a) index"),
         ("no predicate: SQL max(a)", "RESULT max(a) index"), ("no predicate: Cypher min(a)", "RESULT Cypher min(a) index"),
         ("no predicate: Cypher max(a)", "RESULT Cypher max(a) index")]
long_warm = [s for name, s in report["stages"].items() if name.startswith("w0-")]
if long_warm:
    figs = long_warm[0]["figures"]
    table = ["## Long warm-up (w0, B / A)", "", "| figure | early (executions 1,000 to 1,999) | after the warm-up |", "|---|---|---|"]
    survive, gone, open_ = [], [], []
    for label, start in [w for w in WHERE if w[0] in RANGE] + TWINS:
        pair = []
        for window in (" early ", " warm "):
            f = next((f for f in figs if f["name"].lstrip("('").startswith(start) and window in f["name"]), None)
            pair.append(f)
        table.append(f"| {label} | " + " | ".join("-" if f is None else fmt(f) for f in pair) + " |")
        if label in RANGE:
            f = pair[1]
            if f is not None and f["cls"] == "REGRESSION":
                survive.append(label)
            elif f is not None and f["cls"] != "WEAK" and f["ratio"] < 1.05:
                gone.append(label)
            else:
                open_.append(label)
    if survive:
        verdict = f"the gap SURVIVES the warm-up (REGRESSION) on {len(survive)} of {len(RANGE)} range statements: {'; '.join(survive)}."
    elif len(gone) == len(RANGE):
        verdict = f"the gap does NOT survive the warm-up: all {len(RANGE)} range statements are below 1.05 with 10 or more clean pairs. The bisect is not worth running."
    else:
        verdict = f"NOT DECIDED: no range statement is a REGRESSION after the warm-up, but these are not shown below 1.05: {'; '.join(open_)}."
    md[4:4] = table + ["", "Verdict by the rule fixed before the run: " + verdict, ""]

scored = {name: s for name, s in report["stages"].items() if not name.startswith("w0-")}
chain = [r for r in rows("stages.tsv") if not r[0].startswith("w0-")]
if scored:
    table = ["## Where the steps are", "",
             "Ratio test / ref per stage; `R` = REGRESSION, `I` = IMPROVED, `W` = WEAK (too few clean pairs), no letter = FLAT. Product = all "
             f"{len(chain)} bisect stages multiplied (the chain from the first arm to the last), shown only when every stage has a ratio.", "",
             "| figure | " + " | ".join(k.rsplit("-jdk", 1)[0] for k in scored) + " | product |", "|---" * (len(scored) + 2) + "|"]
    for label, start in WHERE:
        cells, product, n_ratio = [], 1.0, 0
        for s in scored.values():
            f = next((f for f in s["figures"] if f["name"].lstrip("('").startswith(start)), None)
            if f is None or f.get("ratio") is None:
                cells.append("-")
                continue
            product *= f["ratio"]
            n_ratio += 1
            cells.append(f"{f['ratio']:.3f}" + {"REGRESSION": " R", "IMPROVED": " I", "WEAK": " W"}.get(f["cls"], ""))
        total = f"{product:.3f}" if n_ratio == len(chain) else "-"
        table.append(f"| {label} | " + " | ".join(cells) + f" | {total} |")
    at = md.index(next(line for line in md if line.startswith("## ") and not line.startswith("## Long warm-up")))
    md[at:at] = table + [""]
with open(os.path.join(out, "SUMMARY.md.new"), "w") as fh:
    fh.write("\n".join(md) + "\n")
os.replace(os.path.join(out, "SUMMARY.md.new"), os.path.join(out, "SUMMARY.md"))
with open(os.path.join(out, "score.json"), "w") as fh:
    json.dump(report, fh, indent=1, default=str)
print(f"scored {len(report['stages'])} stage(s): {os.path.join(out, 'SUMMARY.md')}")
