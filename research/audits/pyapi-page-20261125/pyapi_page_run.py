"""Plan A: the two page arms of the fitness study. A thin layer over the finished study's harness (imported, not copied): the cells `arcadedb-page` and
`arcadedb-jvm-page` are the AFTER build (same wheels, environment, store templates, tasks, prompts, sandbox, scorer, rounds) with ONE change: the page
page/sql-for-sql-users.adoc is appended to the documentation. They are compared with the AFTER cells of the finished study (no new calls for those).

  pyapi_page_run.py estimate                      the registered estimate from the measured after-wave usage (writes pyapi_page_estimate.json and the ledger caps)
  pyapi_page_run.py gold                          the reference solution of every task on both page cells (same sandbox and scorer)
  pyapi_page_run.py dry                           the whole chain against the stub model over a mock transport, no network (one sample per task)
  pyapi_page_run.py init                          the episodes: 34 tasks x 3 samples x 2 cells for Haiku and for Sonnet
  pyapi_page_run.py plan  --model M --round K     the requests of one round and the guard figures, nothing sent
  pyapi_page_run.py chain --model M               rounds 1 to 4 (needs ANTHROPIC_API_KEY in the environment of this command); resumable
  pyapi_page_run.py table                         page arms against the after arms (registered paired rule)
Never claude-opus-5-5 and never claude-fable-5-2: any other model than Haiku and Sonnet is refused.
"""
import argparse
import collections
import glob
import gzip
import hashlib
import json
import os
import random
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
BENCH = os.path.dirname(HERE)
FIT = os.path.join(BENCH, "pyapi-fitness-20261125")
sys.path.insert(0, FIT)
sys.path.insert(0, os.path.join(BENCH, "pg-llm-arm-20261123"))
import pyapi_arms as A  # noqa: E402
import pyapi_refs as REF  # noqa: E402
import pyapi_run as R  # noqa: E402
import pyapi_sandbox as X  # noqa: E402
import pyapi_tasks as T  # noqa: E402

L = R.L
MODELS = ["claude-haiku-5-5", "claude-sonnet-5-5"]
CELLS = ["arcadedb-page", "arcadedb-jvm-page"]
AFTER = {c: c.replace("-page", "-after") for c in CELLS}
PAGE = os.path.join(HERE, "page", "sql-for-sql-users.adoc")
LEDGER = os.environ.get("PYAPI_PAGE_LEDGER", os.path.join(HERE, "pyapi_page_ledger.json"))
RUN = os.environ.get("PYAPI_PAGE_RUN", os.path.join(A.WORK_ROOT, "run-page"))
ARM_CAP = 6.0  # this arm, in its own ledger
GLOBAL_CAP = 94.52 + 92  # every LLM ledger of the bench notes together (owner's plan of 2026-11-25): the run refuses beyond it
STOP = 1.25  # a model stops when its spend plus the next batch would pass 1.25 times its registered estimate
DEFECTIVE = ["R3", "F4", "K4"]  # found in the finished study; the 31-task analysis is registered here, before any call

# ------------------------------------------------------------------------------------------------ the one change: the cells and their documentation
for _c in CELLS:
    A.SPEC[_c] = dict(A.SPEC[AFTER[_c]], doc="arcadedb-page")
    A.ALL_CELLS.append(_c)
A.WAVES["page"] = list(CELLS)
_alias, _docs = X.alias, R.docs_text
X.alias = lambda cell: AFTER[cell] if cell in AFTER else _alias(cell)


def page_block():
    return "===== Documentation page: ArcadeDB SQL for people who know other SQL =====\n" + open(PAGE, encoding="utf-8").read() + "\n"


def docs_text(cell):
    return _docs(AFTER[cell]) + page_block() if cell in AFTER else _docs(cell)


R.docs_text = docs_text


def estimate_file():
    return R.jload(os.path.join(HERE, "pyapi_page_estimate.json"))


def ensure_ready(wave):
    assert wave == "page"
    for c in CELLS:
        if not A.available(c):
            sys.exit(f"refuse: no after wheel is recorded for {c}")
        X.env_of(c)
    est = estimate_file()
    if not est or est["page_sha256"] != hashlib.sha256(open(PAGE, "rb").read()).hexdigest():
        sys.exit("refuse: the page differs from the registered one (or `estimate` has not run)")


# ------------------------------------------------------------------------------------------------ money
def other_ledgers():
    """Every live LLM ledger of the bench notes except this arm's own (the dated snapshots under results-*/ are copies and are not counted)."""
    out = {}
    for p in sorted(glob.glob(os.path.join(BENCH, "*", "*ledger*.json"))):
        if os.path.abspath(p) in (os.path.abspath(LEDGER), os.path.join(HERE, "pyapi_page_ledger.json")):
            continue
        d = json.load(open(p))
        out[os.path.relpath(p, BENCH)] = round(sum(e.get("usd_batch_price", e.get("usd", 0.0)) for e in d.get("entries", [])), 4)
    return out


def other_spent():
    return sum(other_ledgers().values())


def after_data():
    def load(name):
        with gzip.open(os.path.join(FIT, "results", name + ".gz"), "rt", encoding="utf-8") as f:
            return [json.loads(x) for x in f if x.strip()]
    sc = [r for r in load("scored.jsonl") if r["cell"] in AFTER.values() and r["model"] in MODELS]
    return sc


def calibration():
    """Per model: characters per billed input token (first attempts of the after cells, exact request bytes) and the mean output tokens per request of each round."""
    seed, tasks = T.build_all()
    sizes = {(c, t["id"]): len(_docs_system(c)) + len(R.user_text(c, t)) for c in AFTER.values() for t in tasks}
    sc = after_data()
    out = {}
    for m in MODELS:
        rs = [r for r in sc if r["model"] == m]
        first = [r for r in rs if r["attempt"] == 1]
        cpt = sum(sizes[(r["cell"], r["task"])] for r in first) / sum(r["usage"]["input_tokens"] for r in first)
        outs = {k: sum(r["usage"]["output_tokens"] for r in rs if r["attempt"] == k) / max(1, sum(1 for r in rs if r["attempt"] == k)) for k in range(1, R.MAX_ATTEMPTS + 1)}
        out[m] = {"chars_per_token": cpt, "out_per_request": outs, "requests": len(rs), "input_tokens": sum(r["usage"]["input_tokens"] for r in rs),
                  "output_tokens": sum(r["usage"]["output_tokens"] for r in rs), "usd": L.usd(m, sum(r["usage"]["input_tokens"] for r in rs), sum(r["usage"]["output_tokens"] for r in rs))}
    return out


def _docs_system(cell):
    s = A.SPEC[cell]
    return R.SYSTEM_TPL.format(label=s["label"], py=A.PYTHON, lib=s["lib"], timeout=90, docs=docs_text(cell))


def batch_expected(model, reqs, by):
    """(expected, pessimistic = 1.25 x expected, input tokens) from the exact request bytes and the calibration of the registered estimate."""
    cal = estimate_file()["calibration"][model]
    tin = sum(len(r["system"]) + sum(len(x["content"]) for x in r["messages"]) for r in reqs) / cal["chars_per_token"]
    rnd = (len(reqs[0]["messages"]) + 1) // 2 if reqs else 1
    tout = len(reqs) * cal["out_per_request"][str(rnd)]
    exp = L.usd(model, tin, tout)
    return exp, STOP * exp, tin


def guard(model, scope, pess):
    if model not in MODELS:
        sys.exit(f"refuse: {model} is not part of this arm (Haiku and Sonnet only)")
    led = L.Ledger(LEDGER)
    registered = estimate_file()["per_model"][model]
    mine = led.spent(f"pyapi/{model}/*")
    if mine + pess / STOP > STOP * registered:
        sys.exit(f"STOP: {model} spent {mine:.3f} and the next batch expects {pess / STOP:.3f} USD, more than 1.25 times its registered estimate {registered:.3f}; report before anything else is sent")
    info = led.check(scope, pess, {"pyapi/*": ARM_CAP}, GLOBAL_CAP - other_spent())
    print(f"global: other ledgers {other_spent():.2f} + this arm {led.spent('pyapi/*'):.3f} + pessimistic {pess:.3f} <= {GLOBAL_CAP:.2f}")
    return info


R.ensure_ready, R.other_spent, R.batch_expected, R.guard = ensure_ready, other_spent, batch_expected, guard
R.RUN, R.LEDGER, R.PHASE_CAP, R.STUDY_CAP, R.MODELS = RUN, LEDGER, ARM_CAP, GLOBAL_CAP, MODELS
R.OVERSHOOT = float("inf")  # the stop rule of this arm is the cumulative one of `guard`


def cmd_estimate(a):
    cal = calibration()
    extra_chars = len(page_block())
    per = {m: round(cal[m]["usd"] + L.usd(m, cal[m]["requests"] * extra_chars / cal[m]["chars_per_token"], 0), 4) for m in MODELS}
    est = {"page_sha256": hashlib.sha256(open(PAGE, "rb").read()).hexdigest(), "page_chars": len(open(PAGE, encoding="utf-8").read()), "block_chars": extra_chars,
           "after_measured_usd": {m: round(cal[m]["usd"], 4) for m in MODELS}, "per_model": per, "total": round(sum(per.values()), 4), "arm_cap": ARM_CAP, "global_cap": round(GLOBAL_CAP, 2),
           "other_ledgers": other_ledgers(), "calibration": {m: {"chars_per_token": cal[m]["chars_per_token"], "out_per_request": {str(k): v for k, v in cal[m]["out_per_request"].items()},
                                                             "after_requests": cal[m]["requests"]} for m in MODELS}}
    R.jdump(est, os.path.join(HERE, "pyapi_page_estimate.json"))
    d = R.jload(LEDGER) or {"cap_usd": GLOBAL_CAP, "spent_usd": 0.0, "entries": [], "note": "plan A, the page arms; scopes pyapi/<model>/page/r<k>"}
    d["caps"] = {"pyapi/*": ARM_CAP}
    R.jdump(d, LEDGER)
    print(json.dumps({k: v for k, v in est.items() if k != "calibration"}, indent=1))
    for m in MODELS:
        print(m, "chars per token", round(cal[m]["chars_per_token"], 2))


def cmd_gold(a):
    os.sched_setaffinity(0, {12, 13, 14, 15})
    os.nice(19 - os.nice(0))
    seed, tasks = T.build_all()
    import concurrent.futures
    jobs = [(c, t) for c in CELLS for t in tasks]
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:
        res = list(ex.map(lambda j: (j, X.score_script(j[0], j[1], REF.build_ref(j[0], j[1]), seed)), jobs))
    out = {f"{c}|{t['id']}": v["result"] for (c, t), v in res}
    R.jdump(out, os.path.join(HERE, "gold_results_page.json"))
    for c in CELLS:
        print(f"{c}: reference solution reaches the gold state and answers for {sum(v == 'correct' for k, v in out.items() if k.startswith(c + '|'))} of {len(tasks)} tasks")
    sys.stdout.flush()
    os._exit(0 if all(v == "correct" for v in out.values()) else 1)


def cmd_dry(a):
    run = os.path.join(A.WORK_ROOT, "dry-page")
    import shutil
    shutil.rmtree(run, ignore_errors=True)
    os.makedirs(run)
    led = os.path.join(run, "ledger.json")
    R.jdump({"cap_usd": GLOBAL_CAP, "spent_usd": 0.0, "entries": [], "caps": {"pyapi/*": ARM_CAP}}, led)
    global LEDGER
    LEDGER = led
    R.RUN, R.LEDGER = run, led
    summary = {}
    R.cmd_init(argparse.Namespace(models=",".join(MODELS), wave="page", samples=1))
    stub = R.Stub(run)
    client = R.stub_client(stub)
    for m in MODELS:
        try:
            R.cmd_chain(argparse.Namespace(model=m, wave="page", cpus="12-15", dry_run=False, max_sample=None, round=1), client=client, poll=0)
        except SystemExit as e:  # the stub's token counts are characters / 2, larger than the billed ones: the cumulative stop rule may end the dry chain
            print(f"chain of {m} ended by the guard: {e}")
            summary[f"guard_{m}"] = str(e)
    sc = R.jsonl(os.path.join(run, "scored.jsonl"))
    summary.update({"episodes": len(R.episode_rows(sc)), "attempts": len(sc), "verdicts": dict(collections.Counter(r["result"] for r in sc))})
    summary["page_in_system_text_of_page_cells_only"] = all(page_block() in R.system_text(c) for c in CELLS) and not any(page_block() in R.system_text(AFTER[c]) for c in CELLS)
    R.jdump(summary, os.path.join(HERE, "pyapi_page_dry_summary.json"))
    print(json.dumps(summary))
    sys.stdout.flush()
    os._exit(0)


# ------------------------------------------------------------------------------------------------ analysis: page arms against after arms
def compare_rows(sc_page, sc_after):
    from pyapi_make_result import category
    seed, tasks = T.build_all()
    lines = ["| model | tasks | packages | measure | after | page | page minus after, points [95% bootstrap over tasks] | reading |", "|---|---|---|---|---|---|---|---|"]
    for m in MODELS:
        for label, keep in (("all 34", lambda t: True), ("31 (without R3, F4, K4)", lambda t: t not in DEFECTIVE)):
            for pk, pcs in (("both", CELLS), ("arcadedb", ["arcadedb-page"]), ("arcadedb-jvm", ["arcadedb-jvm-page"])):
                for measure in ("first try", "within 4", "first attempts with an SQL syntax error"):
                    vals = []
                    for sc, cells in ((sc_after, [AFTER[c] for c in pcs]), (sc_page, pcs)):
                        rs = [r for r in sc if r["model"] == m and r["cell"] in cells and keep(r["task"])]
                        eps = R.episode_rows(rs)
                        per = collections.defaultdict(list)
                        if measure == "first attempts with an SQL syntax error":
                            for r in rs:
                                if r["attempt"] == 1:
                                    per[r["task"]].append(r["result"] == "exception" and category(r) == "SQL syntax error")
                        else:
                            for e in eps:
                                per[e["task"]].append(e["ok_at"] == 1 if measure == "first try" else bool(e["ok_at"]))
                        vals.append(per)
                    a, b = vals
                    if not a or not b:
                        continue
                    ts = sorted(set(a) & set(b))
                    rng = random.Random(7)
                    share = lambda d, t: sum(d[t]) / len(d[t])  # noqa: E731
                    diffs = sorted(sum(share(b, t) - share(a, t) for t in pick) / len(pick) for pick in ([rng.choice(ts) for _ in ts] for _ in range(2000)))
                    point = sum(share(b, t) - share(a, t) for t in ts) / len(ts)
                    lo, hi = diffs[50], diffs[1949]
                    ka, na, kb, nb = sum(map(sum, a.values())), sum(map(len, a.values())), sum(map(sum, b.values())), sum(map(len, b.values()))
                    reading = "differs" if (lo > 0 or hi < 0) else "not distinguishable"
                    lines.append(f"| {m} | {label} | {pk} | {measure} | {R.pct(ka, na)} | {R.pct(kb, nb)} | {100 * point:+.1f} [{100 * lo:+.1f}, {100 * hi:+.1f}] | {reading} |")
    return "\n".join(lines)


def cmd_table(a):
    sc = R.jsonl(os.path.join(RUN, "scored.jsonl"))
    txt = compare_rows(sc, after_data()) + "\n\n" + R.table(sc)
    open(os.path.join(RUN, "table-page.md"), "w").write(txt + "\n")
    print(txt[:6000])


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("estimate", "gold", "dry", "init", "plan", "chain", "table"):
        p = sub.add_parser(name)
        p.add_argument("--model", choices=MODELS)
        p.add_argument("--round", type=int, default=1)
        p.add_argument("--cpus", default="12-15")
    a = ap.parse_args()
    a.wave, a.max_sample, a.dry_run, a.samples, a.models = "page", None, False, R.SAMPLES, ",".join(MODELS)
    if a.cmd in ("plan", "chain"):
        if not a.model:
            sys.exit("--model is needed")
        ensure_ready("page")
    {"estimate": cmd_estimate, "gold": cmd_gold, "dry": cmd_dry, "init": R.cmd_init, "plan": R.cmd_plan, "chain": R.cmd_chain, "table": cmd_table}[a.cmd](a)


if __name__ == "__main__":
    main()
