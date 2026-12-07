"""Writes RESULT.md (private) and POST-result.md (public) of the Python API fitness study. Every number is computed here from the committed copy of the run
files (results/*.jsonl.gz), the ledger, the documentation manifest, the gold files and git; none is typed. The public file is checked for dashes, private paths,
the key file name, "we" and "owner" and refused when a check fails. No model call, no key, no network.

  uv run --no-project --python 3.12 python pyapi_make_result.py
"""
import collections
import gzip
import hashlib
import json
import os
import random
import re
import subprocess
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "pg-llm-arm-20261123"))
import pyapi_arms as A  # noqa: E402
import pyapi_make_post as POST  # noqa: E402
import pyapi_p5store as S  # noqa: E402
import pyapi_run as RUN  # noqa: E402
import pyapi_tasks as T  # noqa: E402

L = RUN.L
TITLE = "# Result: Python API fitness of the ArcadeDB Python bindings, before and after the open pull requests"
REGISTERED = "00cb344a8"  # the commit of the pre-registration, before the first model call
MODELS = RUN.MODELS
CELLS = A.ALL_CELLS
BASE = ["sqlite3", "duckdb", "ladybug"]
ADB = ["arcadedb-before", "arcadedb-after", "arcadedb-jvm-before", "arcadedb-jvm-after"]
NAME = {"sqlite3": "sqlite3", "duckdb": "DuckDB", "ladybug": "LadybugDB", "arcadedb-before": "`arcadedb` before", "arcadedb-after": "`arcadedb` after",
        "arcadedb-jvm-before": "`arcadedb-jvm` before", "arcadedb-jvm-after": "`arcadedb-jvm` after"}
M = {m: "`" + m + "`" for m in MODELS}
DEFECTIVE = ["R3", "F4", "K4"]  # found in the results: see the text; the script asserts that they hold every failure left after repair
CATS = [("transaction not begun", r"Transaction not begun|transaction_not_begun"),
        ("database exists or is missing (open or create)", r"Database '[^']*' (already exists|does not exist)|database_already_exists|database_not_found|Failed to (create|open) database"),
        ("SQL syntax error", r"CommandSQLParsingException|QuerySyntaxError|\[syntax_error\]"),
        ("unknown SQL function", r"Unknown function"),
        ("schema: type or property", r"SchemaException|SchemaError|type_not_found")]
PY_ERRORS = ("TypeError", "KeyError", "AttributeError", "NameError", "ValueError", "IndexError", "ImportError", "ModuleNotFoundError", "SyntaxError", "IndentationError")


def load(name):
    with gzip.open(os.path.join(HERE, "results", name + ".gz"), "rt", encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def jl(name):
    return json.load(open(os.path.join(HERE, name)))


def git(*args):
    return subprocess.run(["git", "-C", HERE, *args], capture_output=True, text=True, check=True).stdout.strip()


def table(head, rows):
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(str(x) for x in r) + " |" for r in rows])


def prop(k, n):
    lo, hi = L.wilson(k, n)
    return f"{k}/{n} = {100 * k / n:.1f}% [{100 * lo:.1f}, {100 * hi:.1f}]"


def overlap(k1, n1, k2, n2):
    a, b = L.wilson(k1, n1), L.wilson(k2, n2)
    return not (a[1] < b[0] or b[1] < a[0])


def category(r):
    text = (r.get("stderr_tail") or "") + "\n" + str(r.get("error_sig"))
    for name, pat in CATS:
        if re.search(pat, text):
            return name
    if r.get("error_type") in PY_ERRORS:
        return "Python error in the script"
    if r.get("error_type") == "RuntimeError" and not re.search(r"exception|Binder|Runtime exception|Parser", str(r.get("error_sig"))):
        return "the script's own check failed"
    return "other engine error"


def build():
    scored, attempts = load("scored.jsonl"), load("attempts.jsonl")
    seed, tasks = T.build_all()
    by_task = {t["id"]: t for t in tasks}
    led = jl("pyapi_ledger.json")
    docs = jl("docs/MANIFEST.json")["docs"]
    man = json.load(gzip.open(os.path.join(HERE, "results", "manifest.json.gz"), "rt"))
    eps = RUN.episode_rows(scored)
    E = collections.defaultdict(list)
    for e in eps:
        E[(e["model"], e["cell"])].append(e)
    attkey = {(a["eid"], a["attempt"]): a for a in attempts}
    BC = collections.defaultdict(list)
    for r in scored:
        BC[(r["model"], r["cell"])].append(r)
    n_ep = len(tasks) * RUN.SAMPLES
    assert all(len(E[(m, c)]) == n_ep for m in MODELS for c in CELLS), "every model and arm has all its first attempts"
    complete = {(m, c): all(e["closed"] for e in E[(m, c)]) for m in MODELS for c in CELLS}
    incomplete = [(m, c) for (m, c), ok in complete.items() if not ok]
    assert incomplete == [(MODELS[2], c) for c in A.AFTER_CELLS], incomplete
    rounds = {(m, w): sorted({r["attempt"] for r in scored if r["model"] == m and r["wave"] == w}) for m in MODELS for w in ("base", "after")}
    assert all(not x["failed_generation"] for x in scored)

    def k_first(m, c, X=E):
        return sum(e["ok_at"] == 1 for e in X[(m, c)])

    def k_final(m, c, X=E):
        return sum(bool(e["ok_at"]) for e in X[(m, c)])

    def shares(m, c, fn, X=E):
        d = collections.defaultdict(list)
        for e in X[(m, c)]:
            d[e["task"]].append(fn(e))
        return {t: sum(v) / len(v) for t, v in d.items()}

    def paired(m, ca, cb, fn, X=E):
        """share(cb) minus share(ca) over tasks, with the 95% bootstrap interval over tasks (the harness's seed and size)."""
        a, b = shares(m, ca, fn, X), shares(m, cb, fn, X)
        ts = sorted(set(a) & set(b))
        rng = random.Random(7)
        diffs = sorted(sum(b[t] - a[t] for t in pick) / len(pick) for pick in ([rng.choice(ts) for _ in ts] for _ in range(2000)))
        point = sum(b[t] - a[t] for t in ts) / len(ts)
        return point, diffs[int(0.025 * 2000)], diffs[int(0.975 * 2000) - 1]

    FIRST = ("first try", lambda e: e["ok_at"] == 1, k_first)
    FINAL = ("within 4", lambda e: bool(e["ok_at"]), k_final)

    def compare(m, ca, cb, measure, X=E):
        _, fn, kf = measure
        d, lo, hi = paired(m, ca, cb, fn, X)
        n_ = len(X[(m, ca)])
        ov = overlap(kf(m, ca, X), n_, kf(m, cb, X), n_)
        zero = lo <= 0 <= hi
        dist = (not ov) and (not zero)
        word = ("distinguishable, " + ("higher" if d > 0 else "lower")) if dist else "not distinguishable"
        note = " (the paired interval excludes 0, the Wilson intervals overlap)" if (not dist and ov and not zero) else \
               " (the Wilson intervals are disjoint, the paired interval contains 0)" if (not dist and not ov and zero) else ""
        return {"d": d, "lo": lo, "hi": hi, "overlap": ov, "dist": dist, "text": f"{100 * d:+.1f} [{100 * lo:+.1f}, {100 * hi:+.1f}]", "word": word, "note": note}

    out = {}
    # ---- the three tasks that are defective as I converted them (found in the results, after the calls)
    gold_answers = {t["id"]: t["answers"] for t in tasks}
    fail4 = collections.Counter(e["task"] for e in eps if complete[(e["model"], e["cell"])] and not e["ok_at"])
    assert set(fail4) == set(DEFECTIVE), fail4
    dt = []
    for tid in DEFECTIVE:
        row = [f"`{tid}`"]
        for m in MODELS:
            es = [e for e in eps if e["task"] == tid and e["model"] == m and complete[(m, e["cell"])]]
            row.append(f"{sum(not e['ok_at'] for e in es)}/{len(es)}")
        dt.append(row)
    out["defect_table"] = table(["task: episodes not solved within 4 attempts (all complete arms)"] + [M[m] for m in MODELS], dt)
    r3 = [r for r in scored if r["task"] == "R3" and r["result"] != "correct"]
    r3_kept = sum(1 for r in r3 if r["result"] == "wrong_state" and "Memory" in (r["diff"] or {}) and [x for x in r["diff"]["Memory"]["extra_sample"] if x[3] == 2 and "Lisbon conference" in x[1]])
    r3_raise = sum(1 for r in r3 if r["result"] == "exception" and re.search(r"(?i)earlier|older|prior|previous|existing|old memory", str(r["error_sig"])))
    from_fk = [r for r in scored if r["task"] in ("F4", "K4") and r["result"] == "wrong_answer"]
    extra_line = sum(1 for r in from_fk if len(r["answers"]) > 1 and S.answer_ok(gold_answers[r["task"]][0], r["answers"][0]))
    out["defect_text"] = (f"`R3`: its second step still says that a memory \"was stored some time ago\", a sentence that came from a two-session task and means the memory of step 1. In one script it reads like an older memory: "
                          f"of {len(r3)} failed `R3` attempts, {r3_kept} ended with the new memory left at its old importance and {r3_raise} raised because the script found no older memory. "
                          f"`F4` and `K4`: the one answer they ask for belongs to step 1, but the sentence that asks for it stands after step 2, and the scorer takes the last `ANSWER:` line. "
                          f"Of {len(from_fk)} wrong-answer attempts on these two tasks, {extra_line} printed the right count first and a second `ANSWER:` line after it. The reference solutions follow the intended reading, so the gold check could not find this.")
    clean = {k: [e for e in v if e["task"] not in DEFECTIVE] for k, v in E.items()}
    n_clean = (len(tasks) - len(DEFECTIVE)) * RUN.SAMPLES
    assert all(e["ok_at"] for (m, c), v in clean.items() if complete[(m, c)] for e in v)
    out["n_clean"], out["clean_tasks"] = n_clean, len(tasks) - len(DEFECTIVE)
    cm = [(M[m], NAME[c], prop(sum(e["ok_at"] == 1 for e in clean[(m, c)]), n_clean)) for m in MODELS for c in CELLS]
    out["clean_main"] = table(["model", "arm", f"first try, {len(tasks) - len(DEFECTIVE)} tasks"], cm)
    cba, cba_dist = [], []
    for m in MODELS:
        for pkg in ("arcadedb", "arcadedb-jvm"):
            r = compare(m, pkg + "-before", pkg + "-after", ("first try", lambda e: e["ok_at"] == 1, k_first), clean)
            cba.append((M[m], f"`{pkg}`", f"{k_first(m, pkg + '-before', clean)}/{n_clean}", f"{k_first(m, pkg + '-after', clean)}/{n_clean}", r["text"], r["word"] + r["note"]))
            if r["dist"]:
                cba_dist.append(f"{M[m]} `{pkg}`")
    out["clean_ba"] = table(["model", "package", "first try before", "after", "after minus before, points [95%]", "reading"], cba)
    cg, cg_n = [], 0
    for m in MODELS:
        for c in ADB:
            for base in BASE:
                r = compare(m, base, c, ("first try", lambda e: e["ok_at"] == 1, k_first), clean)
                cg_n += 1
                cg.append((m, NAME[c], NAME[base], r))
    cd = [x for x in cg if x[3]["dist"]]
    assert all(x[3]["d"] < 0 for x in cd), "a distinguishable gap where ArcadeDB is higher: reword"
    per_model = ", ".join(f"{sum(1 for x in cd if x[0] == m)} of {sum(1 for x in cg if x[0] == m)} for {M[m]}" for m in MODELS)
    out["clean_gap"] = table(["model", "ArcadeDB arm", "baseline", "first try: ArcadeDB minus baseline, points [95%]", "reading"],
                             [(M[m], c, b, r["text"], r["word"] + r["note"]) for m, c, b, r in cg])
    out["clean_sentence"] = (f"Without the three tasks, every complete arm solves all {n_clean} episodes within 4 attempts, for every model. On the first try, "
                             + (f"{len(cba_dist)} of {len(cba)} before-against-after comparisons are distinguishable ({', '.join(cba_dist)})" if cba_dist else f"none of the {len(cba)} before-against-after comparisons is distinguishable")
                             + f", and {len(cd)} of {cg_n} comparisons with a baseline are, each with ArcadeDB lower ({per_model}).")
    # ---- what ran
    ran = []
    for m in MODELS:
        for w in ("base", "after"):
            rs = [r for r in scored if r["model"] == m and r["wave"] == w]
            ran.append((M[m], w, len([e for e in eps if e["model"] == m and e["wave"] == w]), ", ".join(str(x) for x in rounds[(m, w)]), len(rs)))
    out["ran"] = table(["model", "wave", "episodes", "rounds run", "attempts"], ran)
    out["n_ep"], out["n_tasks"], out["n_att"] = n_ep, len(tasks), len(scored)
    # ---- main table
    rows = []
    for m in MODELS:
        for c in CELLS:
            rows.append((M[m], NAME[c], prop(k_first(m, c), n_ep), prop(k_final(m, c), n_ep) if complete[(m, c)] else "not run"))
    out["main"] = table(["model", "arm", "first try", "within 4 attempts"], rows)
    # ---- before against after
    ba, ba_words, harness = [], [], RUN.table(scored)
    for m in MODELS:
        for pkg in ("arcadedb", "arcadedb-jvm"):
            cb, ca = pkg + "-before", pkg + "-after"
            for meas in (FIRST, FINAL):
                if meas is FINAL and not complete[(m, ca)]:
                    ba.append((M[m], f"`{pkg}`", meas[0], f"{meas[2](m, cb)}/{n_ep}", "not run", "not run", "no comparison"))
                    continue
                r = compare(m, cb, ca, meas)
                d_, lo_, hi_ = r["d"], r["lo"], r["hi"]
                assert f"| {m} | {pkg} | {meas[0]} |" in harness and f"{100 * d_:+.1f} [{100 * lo_:+.1f}, {100 * hi_:+.1f}]" in harness, "differs from the harness table"
                ba.append((M[m], f"`{pkg}`", meas[0], f"{meas[2](m, cb)}/{n_ep}", f"{meas[2](m, ca)}/{n_ep}", r["text"], r["word"] + r["note"]))
                ba_words.append((m, pkg, meas[0], r))
    out["ba"] = table(["model", "package", "measure", "before", "after", "after minus before, points [95%]", "reading"], ba)
    dist = [x for x in ba_words if x[3]["dist"]]
    if dist:
        out["ba_sentence"] = f"{len(dist)} of the {len(ba_words)} complete before-against-after comparisons are distinguishable by the registered rule: " + "; ".join(f"{M[m]}, `{p}`, {meas}: {r['text']} points" for m, p, meas, r in dist) + ". All the others are not distinguishable, which does not mean equal."
    else:
        out["ba_sentence"] = f"None of the {len(ba_words)} complete before-against-after comparisons is distinguishable by the registered rule. That does not mean the two builds are equal: with {n_ep} episodes per model and arm only a large difference would show."
    out["dist_ba"] = len(dist)
    # ---- gap to the baselines
    gap, below = [], collections.defaultdict(list)
    for m in MODELS:
        for c in ADB:
            for base in BASE:
                r1 = compare(m, base, c, FIRST)
                if complete[(m, c)]:
                    r4 = compare(m, base, c, FINAL)
                    t4 = f"{r4['text']}, {r4['word']}"
                    if r4["dist"]:
                        below[(m, "within 4 attempts", r4["d"] > 0)].append(f"{NAME[c]} against {NAME[base]}")
                else:
                    t4 = "not run"
                if r1["dist"]:
                    below[(m, "first try", r1["d"] > 0)].append(f"{NAME[c]} against {NAME[base]}")
                gap.append((M[m], NAME[c], NAME[base], f"{r1['text']}, {r1['word']}", t4))
    out["gap"] = table(["model", "ArcadeDB arm", "baseline", "first try: ArcadeDB minus baseline", "within 4: ArcadeDB minus baseline"], gap)
    total_cmp = len(gap) + sum(1 for g in gap if g[4] != "not run")
    if below:
        out["gap_sentence"] = f"Of {total_cmp} complete comparisons with a baseline, {sum(len(v) for v in below.values())} are distinguishable: " + "; ".join(
            f"{M[m]}, {meas}, ArcadeDB {'higher' if up else 'lower'}: " + ", ".join(v) for (m, meas, up), v in below.items()) + ". The rest are not distinguishable."
    else:
        out["gap_sentence"] = f"None of the {total_cmp} complete comparisons with a baseline is distinguishable by the registered rule."
    pts = []
    for m in MODELS:
        adb_first = [k_first(m, c) for c in ADB]
        base_first = [k_first(m, c) for c in BASE]
        pts.append(f"{M[m]}: ArcadeDB arms {100 * min(adb_first) / n_ep:.1f} to {100 * max(adb_first) / n_ep:.1f} percent first try, baselines {100 * min(base_first) / n_ep:.1f} to {100 * max(base_first) / n_ep:.1f} percent")
    out["gap_ranges"] = "; ".join(pts) + "."
    # ---- verdicts of first attempts
    v = []
    for m in MODELS:
        for c in CELLS:
            cnt = collections.Counter(r["result"] for r in BC[(m, c)] if r["attempt"] == 1)
            v.append((M[m], NAME[c], cnt["exception"], cnt["wrong_state"] + cnt["wrong_both"], cnt["wrong_answer"], cnt["timeout"] + cnt["no_code"]))
    out["verdicts"] = table(["model", "arm", "raised", "wrong store", "wrong answer only", "timeout or no code"], v)
    # ---- error classes
    cat_names = [n for n, _ in CATS] + ["Python error in the script", "the script's own check failed", "other engine error"]
    first_rows = []
    for m in MODELS:
        cnt = {c: collections.Counter(category(r) for r in BC[(m, c)] if r["attempt"] == 1 and r["result"] == "exception") for c in ADB}
        for name in cat_names:
            if any(cnt[c][name] for c in ADB):
                first_rows.append((M[m], name, *[cnt[c][name] for c in ADB]))
    out["err_first"] = table(["model", "error class"] + [NAME[c] for c in ADB], first_rows)
    hs = [r for r in scored if r["model"] in MODELS[:2] and r["cell"] in ADB]
    hs_cat = {c: collections.Counter(category(r) for r in hs if r["cell"] == c and r["result"] == "exception") for c in ADB}
    hs_att = {c: sum(1 for r in hs if r["cell"] == c) for c in ADB}
    out["err_all"] = table(["error class (all attempts, Haiku and Sonnet together)"] + [NAME[c] for c in ADB],
                           [(n, *[hs_cat[c][n] for c in ADB]) for n in cat_names if any(hs_cat[c][n] for c in ADB)] + [("attempts in total", *[hs_att[c] for c in ADB])])

    def count_cat(name, cells):
        return sum(1 for r in scored if r["cell"] in cells and r["result"] == "exception" and category(r) == name)
    before_cells, after_cells = ["arcadedb-before", "arcadedb-jvm-before"], ["arcadedb-after", "arcadedb-jvm-after"]
    n_att_b, n_att_a = sum(1 for r in scored if r["cell"] in before_cells), sum(1 for r in scored if r["cell"] in after_cells)
    tx_b, tx_a = count_cat(CATS[0][0], before_cells), count_cat(CATS[0][0], after_cells)
    oc_b, oc_a = count_cat(CATS[1][0], before_cells), count_cat(CATS[1][0], after_cells)
    syn = []
    syn_dist = []
    for m in MODELS:
        for pkg in ("arcadedb", "arcadedb-jvm"):
            kb, ka = (sum(1 for r in BC[(m, pkg + s)] if r["attempt"] == 1 and r["result"] == "exception" and category(r) == CATS[2][0]) for s in ("-before", "-after"))
            ov = overlap(kb, n_ep, ka, n_ep)
            syn.append((M[m], f"`{pkg}`", prop(kb, n_ep), prop(ka, n_ep), "not distinguishable" if ov else "distinguishable"))
            if not ov:
                syn_dist.append(f"{M[m]} `{pkg}`")
    out["syn"] = table(["model", "package", "first attempts with an SQL syntax error, before", "after", "reading"], syn)
    syn_all_b, syn_all_a = count_cat(CATS[2][0], before_cells), count_cat(CATS[2][0], after_cells)

    def form(r):
        t = r["stderr_tail"] or ""
        reply = attkey[(r["eid"], r["attempt"])]["reply"] or ""
        if "no viable alternative at input 'DELETE EDGE'" in t:
            return "`DELETE EDGE ...` is refused by the parser"
        if "missing FROM at" in t and re.search(r"DELETE\s+VERTEX\s+(?!FROM\b)\S", reply):
            return "`DELETE VERTEX <type or record id> ...` without `FROM` is refused by the parser"
        return "another statement"
    fb = collections.Counter(form(r) for r in scored if r["cell"] in before_cells and r["result"] == "exception" and category(r) == CATS[2][0])
    fa = collections.Counter(form(r) for r in scored if r["cell"] in after_cells and r["result"] == "exception" and category(r) == CATS[2][0])
    out["forms"] = table(["statement that raised the syntax error (all attempts, all models)", "before", "after"], [(k, fb[k], fa[k]) for k in sorted(set(fb) | set(fa), key=lambda k: -(fb[k] + fa[k]))])
    delete_share_b = sum(n for k, n in fb.items() if k != "another statement")
    delete_share_a = sum(n for k, n in fa.items() if k != "another statement")
    names_b = collections.Counter(r["error_type"] for r in scored if r["cell"] in before_cells and r["result"] == "exception")
    names_a = collections.Counter(r["error_type"] for r in scored if r["cell"] in after_cells and r["result"] == "exception")
    out["names"] = table(["exception type in the last traceback line (all attempts, all models)", "before", "after"],
                         [(f"`{k}`", names_b[k], names_a[k]) for k in sorted(set(names_b) | set(names_a), key=lambda k: -(names_b[k] + names_a[k]))])
    moved = (f"**Transaction not begun:** {tx_b} of {n_att_b} attempts on the before build and {tx_a} of {n_att_a} on the after build. "
             + ("The error that the auto-transaction default removes never occurred, so there was nothing for it to move. " if tx_b == 0 and tx_a == 0 else "")
             + f"**Open or create (a database that exists or is missing):** {oc_b} before, {oc_a} after (attempts of all models; the Opus after side has first attempts only). "
             + f"**SQL syntax errors:** {syn_all_b} before and {syn_all_a} after over all attempts; on first attempts "
             + ("no model and package differs distinguishably (table below). " if not syn_dist else "the following differ distinguishably: " + ", ".join(syn_dist) + ". ")
             + f"They are the largest class on both builds, and the two refused delete forms account for {delete_share_b} of {syn_all_b} before and {delete_share_a} of {syn_all_a} after. "
             + "What did change is the name and text of the exception: the after build raises named subclasses with a code and a hint where the before build raised `ArcadeDBError` (last table of this section).")
    out["moved"] = moved
    largest_b = max(((sum(hs_cat[c][n] for c in before_cells), n) for n in cat_names))[1]
    assert tx_b == 0 and tx_a == 0 and largest_b == CATS[2][0] and 2 * delete_share_b > syn_all_b and 2 * delete_share_a > syn_all_a, "the short answer's statements no longer hold"
    assert count_cat(CATS[3][0], after_cells) > 0
    out["delete_text"] = f"{delete_share_b} of {syn_all_b} syntax errors before and {delete_share_a} of {syn_all_a} after"
    top = []
    for m in MODELS:
        for c in CELLS:
            cnt = collections.Counter((r["error_sig"] or "(no exception line)")[:90] for r in BC[(m, c)] if r["result"] == "exception")
            for sig, n in cnt.most_common(3):
                top.append((M[m], NAME[c], "`" + sig.replace("|", "/").replace("`", "'").replace("\u2014", "-").replace("\u2013", "-") + "`", n))
    out["top"] = table(["model", "arm", "error (numbers replaced by N, first 90 characters)", "attempts"], top)
    # ---- what each change could show
    write_tasks = {t["id"] for t in tasks if not t["read_only"] and t["id"] not in ("S1", "S2")}

    def scripts(m, cells, task_ids):
        out_ = []
        for r in scored:
            if r["model"] == m and r["cell"] in cells and r["attempt"] == 1 and r["task"] in task_ids:
                out_.append((r, RUN.extract_script(attkey[(r["eid"], 1)]["reply"]) or ""))
        return out_
    tx_rows = []
    for m in MODELS:
        row = [M[m]]
        for cells in (before_cells, after_cells):
            xs = scripts(m, cells, write_tasks)
            k = sum(1 for _, s in xs if re.search(r"\.transaction\(|\.begin\(|run_in_transaction|(?i:\bBEGIN\b;)", s))
            row.append(f"{k}/{len(xs)}")
        s1 = []
        for cells in (before_cells, after_cells):
            xs = scripts(m, cells, {"S1"})
            s1.append(f"{sum(r['result'] == 'correct' for r, _ in xs)}/{len(xs)}")
        xs = scripts(m, after_cells, {"S1"})
        row += s1 + [f"{sum('open_or_create_database' in s for _, s in xs)}/{len(xs)}"]
        tx_rows.append(row)
    out["use"] = table(["model (both packages, first attempts)", "write tasks with an explicit transaction, before", "after", "S1 correct, before", "S1 correct, after", "S1 scripts that call `open_or_create_database`, after"], tx_rows)
    rep = []
    rep_dist = []
    for m in MODELS[:2]:
        vals = []
        for cells in (before_cells, after_cells):
            prev = {(r["eid"], r["attempt"]): r for r in scored if r["model"] == m and r["cell"] in cells}
            nxt = [r for (eid, k), r in prev.items() if k > 1 and prev[(eid, k - 1)]["result"] == "exception"]
            vals.append((sum(r["result"] == "correct" for r in nxt), len(nxt)))
        ov = overlap(vals[0][0], vals[0][1], vals[1][0], vals[1][1])
        rep.append((M[m], prop(*vals[0]), prop(*vals[1]), "not distinguishable" if ov else "distinguishable"))
        if not ov:
            rep_dist.append(M[m])
    out["repair"] = table(["model (both packages)", "next attempt correct after a raised exception, before", "after", "reading"], rep)
    out["rep_dist"] = rep_dist
    # ---- documentation
    da, db = docs["arcadedb-after"]["chars"], docs["arcadedb-before"]["chars"]
    out["doc"] = (f"The after pages are {da} characters against {db} before, {da / db:.2f} times as long, because they describe the new behaviour. The baselines' pages are "
                  + ", ".join(f"{docs[b]['chars'] / db:.2f} ({NAME[b]})" for b in BASE) + " times the before pages and " + ", ".join(f"{docs[b]['chars'] / da:.2f}" for b in BASE) + " times the after pages. "
                  "So a before-against-after difference would mix the change of the library with more and different text, and an after-against-baseline difference is not an effect of the API alone.")
    pages = {k: open(os.path.join(HERE, docs[k]["file"]), encoding="utf-8").read() for k in ("arcadedb-before", "arcadedb-after")}
    assert not any(re.search(r"DELETE\s+(FROM|VERTEX|EDGE)\b", x) for x in pages.values()), "a page shows a delete statement"
    # ---- cost
    cost_rows, per_model = [], {}
    for m in MODELS:
        tot = 0.0
        for c in CELLS:
            u = [r["usage"] for r in BC[(m, c)] if r["usage"]]
            usd = L.usd(m, sum(x["input_tokens"] + (x.get("cache_creation_input_tokens") or 0) + (x.get("cache_read_input_tokens") or 0) for x in u), sum(x["output_tokens"] for x in u))
            tot += usd
            cost_rows.append((M[m], NAME[c], sum(1 for _ in u), sum(x["input_tokens"] for x in u), sum(x["output_tokens"] for x in u), f"{usd:.2f}"))
        per_model[m] = tot
    out["cost"] = table(["model", "arm", "requests", "input tokens", "output tokens", "USD"], cost_rows)
    led_by = {m: sum(e["usd_batch_price"] for e in led["entries"] if e["model"] == m and e["scope"] != "pyapi/canary") for m in MODELS}
    for m in MODELS:
        assert abs(led_by[m] - per_model[m]) < 0.02, (m, led_by[m], per_model[m])
    canary = sum(e["usd_batch_price"] for e in led["entries"] if e["scope"] == "pyapi/canary")
    total = sum(e["usd_batch_price"] for e in led["entries"])
    out["cost_sentence"] = ("By the ledger: " + ", ".join(f"{M[m]} {led_by[m]:.2f} USD" for m in MODELS) + f", the canary {canary:.3f} USD, study total {total:.2f} USD of a cap of {RUN.PHASE_CAP:.0f} USD. "
                            "All prices are batch prices applied to the billed token counts.")
    after_hs = sum(e["usd_batch_price"] for e in led["entries"] if "/after/" in e["scope"] and e["model"] in MODELS[:2])
    out["after_hs"], out["total"], out["led_by"] = after_hs, total, led_by
    # ---- per family
    fam_blocks = []
    for m in MODELS:
        rows = []
        for f in T.FAMILIES:
            for c in CELLS:
                es = [e for e in E[(m, c)] if e["family"] == f]
                rows.append((f, NAME[c], prop(sum(e["ok_at"] == 1 for e in es), len(es)), prop(sum(bool(e["ok_at"]) for e in es), len(es)) if complete[(m, c)] else "not run"))
        fam_blocks.append(f"<details><summary>Per family, {m}</summary>\n\n" + table(["family", "arm", "first try", "within 4 attempts"], rows) + "\n\n</details>")
    out["families"] = "\n\n".join(fam_blocks)
    # ---- private extras
    fail = collections.Counter()
    fail_base = collections.Counter()
    for e in eps:
        if e["ok_at"] != 1:
            (fail if e["cell"] in ADB else fail_base)[e["task"]] += 1
    out["per_task"] = table(["task", "family", f"ArcadeDB first-try failures (of {len(ADB) * len(MODELS) * RUN.SAMPLES})", f"baseline first-try failures (of {len(BASE) * len(MODELS) * RUN.SAMPLES})"],
                            [(t, by_task[t]["family"], n, fail_base[t]) for t, n in fail.most_common(12)])
    gold_after = jl("gold_results_after.json")
    gold_before = jl("gold_results.json")
    out["gold"] = (sum(v["result"] == "correct" for v in gold_before.values()), len(gold_before), sum(v["result"] == "correct" for v in gold_after.values()), len(gold_after))
    changed = git("diff", "--diff-filter=M", "--stat=200", REGISTERED, "HEAD", "--", "*.py", "*.sh")
    out["changed"] = changed
    def functions(ref):
        """top-level name -> source of that function or class, of pyapi_run.py at a commit"""
        text = git("show", f"{ref}:./pyapi_run.py")
        parts = re.split(r"(?m)^(?=(?:def|class) )", text)
        return {re.match(r"(?:def|class) (\w+)", x).group(1): x for x in parts[1:]}
    before_f, after_f = functions(REGISTERED), functions("HEAD")
    changed_functions = sorted(n for n in set(before_f) | set(after_f) if before_f.get(n) != after_f.get(n))
    out["changed_functions"] = changed_functions
    out["only_chain"] = changed_functions == ["cmd_chain"] and " 1 file changed" in changed
    h_base_r1 = [b for k, b in man["batches"].items() if k == "base/h/r1"][0]
    out["h_r1"] = (h_base_r1["n"], sum(1 for r in scored if r["model"] == MODELS[0] and r["wave"] == "base" and r["attempt"] == 1))
    wh = jl("pyapi_wheels.json")
    out["wheels"] = {k: (wh[k]["jvm"]["sha256"][:16], wh[k]["native"]["sha256"][:16], wh[k]["jvm"]["source_commit"][:10]) for k in ("before", "after")}
    return out


def render(o, public):
    w = []
    a = w.append
    a(TITLE + "\n")
    a("This is the result of the study whose pre-registration I posted earlier, with its addendum on the after build. Every number below is generated by a script from the run files and the ledger; none is typed.\n")
    a("## Short answer\n")
    a(f"- {o['ba_sentence']}\n- First try by model: {o['gap_ranges']}\n- Three tasks are defective as I wrote them, and they hold every failure that is left after repair. {o['clean_sentence']}\n- The largest error class of the ArcadeDB arms, on both builds, is SQL syntax errors, and two delete forms that the parser refuses make up most of it ({o['delete_text']}). The strict-transaction error that the main change removes did not occur at all.\n")
    a("## Three defective tasks, found after the calls\n")
    a(o["defect_text"] + "\n")
    a(o["defect_table"] + "\n")
    a(f"The registered figures below use all tasks and are unchanged. Because of the defect I add a second reading without the three tasks ({o['clean_tasks']} tasks, {o['n_clean']} episodes per model and arm). It was not registered: I chose it after seeing the results.\n")
    a(o["clean_ba"] + "\n")
    a("<details><summary>First try without the three tasks, per model and arm</summary>\n\n" + o["clean_main"] + "\n\n</details>\n")
    a("<details><summary>First try without the three tasks, against the baselines</summary>\n\n" + o["clean_gap"] + "\n\n</details>\n")
    a("## What ran\n")
    a(f"{o['n_tasks']} tasks, {RUN.SAMPLES} samples per task, so {o['n_ep']} episodes per model and arm, up to {RUN.MAX_ATTEMPTS} attempts each; {o['n_att']} attempts in all. Haiku and Sonnet are complete on the base and the after wave. Opus is complete on the base wave. The Opus after wave has only round 1, the first attempts: I stopped it because I decided to use no more Opus, not because of any result. So for Opus only the first-try comparison of before against after is complete, and the within 2, within 3 and within 4 figures of its after side do not exist (shown as \"not run\"). The failed first attempts of that side were never repaired.\n")
    a(o["ran"] + "\n")
    a(f"Before the first call of each wave the reference solutions reached the gold state for {o['gold'][0]} of {o['gold'][1]} task and arm pairs of the base wave and {o['gold'][2]} of {o['gold'][3]} of the after wave. "
      f"The before wheels are from commit `{o['wheels']['before'][2]}` (`arcadedb-jvm` sha256 starting `{o['wheels']['before'][0]}`, `arcadedb` starting `{o['wheels']['before'][1]}`), the after wheels from commit `{o['wheels']['after'][2]}` (starting `{o['wheels']['after'][0]}` and `{o['wheels']['after'][1]}`).\n")
    a("## How to read it\n")
    a("Proportions have Wilson 95 percent intervals. A difference is called distinguishable only when the two Wilson intervals are disjoint (the registered reading rule) and the paired bootstrap interval over tasks does not contain 0. Anything else is \"not distinguishable\", which never means equal. Models are never pooled in a success figure.\n")
    a("## Success per model and arm\n")
    a(o["main"] + "\n")
    a("## Before against after\n")
    a(o["ba_sentence"] + "\n")
    a(o["ba"] + "\n")
    a("## The gap to sqlite3, DuckDB and LadybugDB\n")
    a(o["gap_sentence"] + "\n")
    a("<details><summary>All comparisons with a baseline</summary>\n\n" + o["gap"] + "\n\n</details>\n")
    a("## How the first attempts failed\n")
    a(o["verdicts"] + "\n")
    a("## Error classes of the scripts that raised\n")
    a(o["moved"] + "\n")
    a(o["syn"] + "\n")
    a(o["forms"] + "\n")
    a("First attempts of the ArcadeDB arms by error class (each cell is a count out of " + str(o["n_ep"]) + " first attempts):\n")
    a(o["err_first"] + "\n")
    a(o["err_all"] + "\n")
    a(o["names"] + "\n")
    a("<details><summary>The three most frequent errors per model and arm, all attempts</summary>\n\n" + o["top"] + "\n\n</details>\n")
    a("## What each change under test could and could not show\n")
    a("- **Auto-transaction by default (#479, for #478).** Could show: fewer \"Transaction not begun\" errors and shorter code. It could not show an error gain here, because that error did not occur on the before build: its pages state the rule, and the table below counts how often the first scripts opened a transaction on each build.")
    a("- **`open_or_create_database` (#480, for #474).** Only the setup task S1 can show it. The table below gives S1 on both builds and how often the after scripts used the new call.")
    a("- **Error codes and hints (#483, for #475).** A model sees them only after a script raised, in the repair loop. The second table below compares the attempt that follows an exception. That comparison was not registered, rests on few attempts, and is descriptive. Opus has no after-side repairs.")
    a("- **Typing (#481, for #476) and lazy imports (#482, for #477).** Not visible to a model in this design: no type checker runs, nothing about types reaches the prompt beyond the documentation, and import time is not measured. The study says nothing about their value.")
    a("- The five changes are in one build, so no difference could be assigned to one of them.\n")
    a(o["use"] + "\n")
    a(o["repair"] + "\n")
    a("## Limits\n")
    a("**Documentation size.** " + o["doc"] + "\n")
    a(f"**A harness bug that I fixed during the run.** The loop that drives the rounds ended as soon as an earlier round had nothing left to send, so a stopped run could not resume: round 2 would never have been sent. I changed only that loop (`cmd_chain`), rehearsed it against a scripted model, and recorded it in the addendum. Round 1 results were not affected: the Haiku base round 1 ({o['h_r1'][0]} requests, {o['h_r1'][1]} scored attempts) had been collected and scored before the change, and prompts, requests, sandbox and scoring did not change.\n")
    a("**What this does not say.** Three models, one store of a few hundred records, tasks that I wrote, one quickstart-sized documentation per library. It is a measure of correctness and repair, not of speed. A gap between arms mixes what a model already knows, the documentation text and the API.\n")
    a("## Cost\n")
    a(o["cost_sentence"] + "\n")
    a("<details><summary>Cost per model and arm, from the billed token counts</summary>\n\n" + o["cost"] + "\n\n</details>\n")
    a("## What remains, and what a follow-up would test\n")
    a("1. **Deleting records.** Neither the before nor the after pages show a delete statement, and models write delete forms that the parser refuses. A follow-up would add short, tested examples of deleting a vertex, an edge and a set of records to the documentation (or accept the forms in the engine), and measure the forget and consolidate families again.")
    a("2. **SQL dialect in general.** Statements that models carry over from other SQL dialects, such as functions the engine does not have, still raise. A follow-up would test a one-page list of what differs, against the same tasks.")
    a("3. **Silent wrong results.** Scripts that run and leave the wrong store or print the wrong answer give a model only a fixed sentence in repair. The table of first-attempt verdicts shows their share; reading those scripts is the next step and needs no model call.")
    a("4. **Documentation of equal size.** A before-against-after claim needs pages of the same length, or an arm that changes only the pages and not the build.")
    a("5. **The three tasks.** They need their answer sentence next to the step that asks, and `R3` needs to name the memory of step 1. A follow-up would fix them, so that the figures after repair can show a difference at all.")
    a(f"6. **Cost of such a follow-up.** Haiku and Sonnet on the two after arms cost {o['after_hs']:.2f} USD in this study, so a rerun of the ArcadeDB arms with those two models is cheap.\n")
    a(o["families"] + "\n")
    if not public:
        a("## Internal (not for the post)\n")
        a(f"Run files: `results/` (gzipped copies of `~/build-scratch/pyapi-fitness/run/`, sha256 in `results/SHA256SUMS`). Registered commit `{REGISTERED}`. Harness and shell files that existed at registration and changed since:\n")
        a("```\n" + o["changed"] + "\n```\n")
        a("Tasks with the most ArcadeDB first-try failures (all models, both packages and builds), beside the baselines:\n")
        a(o["per_task"] + "\n")
        a("Public text: `POST-result.md`, posted by `post_result.sh` (not run by me).\n")
    return "\n".join(w).rstrip("\n") + "\n"


def main():
    o = build()
    assert o["only_chain"], o["changed"]
    private, public = render(o, False), render(o, True)
    if not POST.check("POST-result.md", public):
        raise SystemExit(1)
    assert len(public) < 65000, len(public)
    open(os.path.join(HERE, "RESULT.md"), "w", encoding="utf-8").write(private)
    open(os.path.join(HERE, "POST-result.md"), "w", encoding="utf-8").write(public)
    print("RESULT.md", len(private), "POST-result.md", len(public), hashlib.sha256(public.encode()).hexdigest()[:16])
    print(o["ba_sentence"])
    print(o["gap_ranges"])
    print(o["cost_sentence"])


if __name__ == "__main__":
    main()
