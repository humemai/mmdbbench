"""Python API fitness study: the harness. Rules: PREREG.md (frozen before any model call). A model that has never seen the library writes ONE Python
script per task from the library's own quickstart-sized documentation; the script runs in a sandbox (pyapi_sandbox.py) against a seeded store; up
to 3 repair attempts show the model the Python traceback. Rounds go through the Batches API (round k = attempt k of every episode still open).

  pyapi_run.py init     --wave base|after --models M,M --samples 3      episodes of a wave (episodes.jsonl), no call
  pyapi_run.py plan     --model M --wave W --round K                      the requests of one round, with the estimate, no call
  pyapi_run.py submit   --model M --wave W --round K [--dry-run]          guard, then the batch (needs ANTHROPIC_API_KEY in the environment of the command)
  pyapi_run.py wait     --model M --wave W --round K                      poll until the batch ended, ingest, write the ledger entry
  pyapi_run.py score    --model M --wave W --round K                      run every new attempt in the sandbox, write verdicts and the feedback
  pyapi_run.py chain    --model M --wave W [--max-sample N]               rounds 1 to 4: plan, submit, wait, score (the command the key is given to)
  pyapi_run.py canary   --model claude-haiku-5-5                          three tiny requests through the Batches API, not data, ledger scope pyapi/canary
  pyapi_run.py estimate                                                   cost per model and cell, scenarios A B C; writes estimate.json and the caps in the ledger
  pyapi_run.py opus-check --wave W                                        the stop rule for claude-opus-5-5
  pyapi_run.py table    [--file scored.jsonl]                             the result tables
  pyapi_run.py dry      [--cells ..] [--samples 1]                        the whole harness against a stub model over a mock transport, no network
The API key is read by anthropic.Anthropic() from ANTHROPIC_API_KEY only; nothing here prints, logs or writes it.
"""
import argparse
import collections
import concurrent.futures
import hashlib
import json
import os
import random
import re
import sys
import threading
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
PG = os.path.join(os.path.dirname(HERE), "pg-llm-arm-20261123")
sys.path.insert(0, HERE)
sys.path.insert(0, PG)
import armlib as L  # noqa: E402  (reused unchanged: Ledger, usd, wilson, sha; its sha256 is frozen in the pre-registration)
import pyapi_arms as A  # noqa: E402
import pyapi_sandbox as X  # noqa: E402
import pyapi_tasks as T  # noqa: E402

MODELS = ["claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5"]  # never claude-fable-5-2
SHORT = {"claude-haiku-5-5": "h", "claude-sonnet-5-5": "s", "claude-opus-5-5": "o"}
MAX_ATTEMPTS = 4  # the first attempt and up to 3 repairs
SAMPLES = 3
STUDY_CAP = 175.0  # the working cap of the whole LLM arm (owner, 2026-11-25); credits expire on 2026-12-05
OWNER_PRIOR_USD = 15.0  # "about 15 spent" (owner): the guard takes the larger of this and the ledgers of phases 1 to 5
PHASE_CAP = 130.0  # this study; 30 of the roughly 160 USD left under the working cap stay for other arms
OVERSHOOT = 1.25  # the owner's rule for Opus: stop when a batch costs more than 25 percent above its estimate
OPUS_TOKENIZER = 1.35  # pessimistic factor on the input tokens of Opus 5.5 (as in phase 4)
CHARS_PER_TOKEN = 2.0  # the conservative ratio of phases 1 to 5
FEEDBACK_TOKENS = 700
SCEN = {"A": dict(f1=0.20, f2=0.50, m=1.5, T=150), "B": dict(f1=0.40, f2=0.60, m=2.5, T=500), "C": dict(f1=0.70, f2=0.80, m=4.0, T=1500)}
RUN = os.environ.get("PYAPI_RUN", os.path.expanduser("~/build-scratch/pyapi-fitness/run"))
LEDGER = os.environ.get("PYAPI_LEDGER", os.path.join(HERE, "pyapi_ledger.json"))
LOCK = threading.Lock()


def P(*a):
    return os.path.join(RUN, *a)


def jload(path, default=None):
    if not os.path.exists(path):
        return default
    return json.load(open(path))


def jdump(obj, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".new", "w") as f:
        json.dump(obj, f, indent=1, default=str)
    os.replace(path + ".new", path)


def jsonl(path):
    if not os.path.exists(path):
        return []
    return [json.loads(line) for line in open(path) if line.strip()]


def append(path, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with LOCK, open(path, "a") as f:
        for r in rows:
            f.write(json.dumps(r, default=str) + "\n")


def pct(k, n):
    lo, hi = L.wilson(k, n)
    return f"{k}/{n} = {100 * k / n:.1f}% [{100 * lo:.1f}, {100 * hi:.1f}]" if n else "0/0"


# ------------------------------------------------------------------------------------------------ the prompts (frozen: their hashes are in the pre-registration)
SYSTEM_TPL = """You write one complete Python script per task, for the long-term memory of a personal assistant, using {label}.

The only documentation you have of the library is the text under "Documentation" below, copied from its official documentation. You have not used this library before.

Rules:
- The script runs once, in a fresh Python {py} process whose current directory is a work folder that holds the store. Only {lib} (with what it depends on) and the Python standard library are installed. There is no network.
- After the process ends, the store is read from disk and compared with what the task asks for: save what the task asks for, and close what the library says to close. A script that raises an exception, or runs longer than {timeout} seconds, fails.
- Every attempt starts again from the original store: nothing that an earlier attempt did is kept.
- Change nothing that the task does not ask for.
- A new record gets the next free id: the largest id of its table plus one. When a task lists several new records, number them in the order listed.
- Print every answer the task asks for as a line `ANSWER: <value>`, in the order the task asks. Other output is ignored.
- Reply with the complete script in one ```python code block. Text outside the block is ignored.

Documentation
=============
{docs}"""
USAGE = """How the store is used:
- Memory holds what was remembered: its content, its kind (event, preference, plan, note, summary), its importance (1 to 5) and the day it was created (text, YYYY-MM-DD).
- Person holds the people and Topic the topics. A memory is filed under topics (ABOUT) and mentions persons (MENTIONS).
- Fact holds one attribute of a person (city, employer, diet) with the days it holds from and to (valid_to is null while the fact is still valid). A fact describes a person (DESCRIBES); a newer fact supersedes the older one it replaces (SUPERSEDES, from the newer fact to the older)."""
FEEDBACK = {
    "exception": "The script failed with an exception. This is the end of its error output (the Python traceback):\n\n```\n{stderr}\n```\n\nReply with the complete corrected script in one ```python code block.",
    "timeout": "The script did not finish within {timeout} seconds and was stopped. Reply with the complete corrected script in one ```python code block.",
    "wrong": "The script ran without an exception, but the store it left, or the answers it printed, are not what the task asks for. No more detail is given. Read the task again and reply with the complete corrected script in one ```python code block.",
    "no_code": "Your reply holds no ```python code block. Reply with the complete script in one ```python code block.",
}


def docs_text(cell):
    m = jload(os.path.join(HERE, "docs", "MANIFEST.json"))["docs"]
    key = A.SPEC[cell]["doc"]
    if key not in m and key == "arcadedb-after":  # until `pyapi_docs.py arcadedb after <sha>` has run, the estimate and the dry run use the before pages
        key = "arcadedb-before"
    return open(os.path.join(HERE, m[key]["file"]), encoding="utf-8").read()


def ensure_ready(wave):
    """A wave runs only when its cells have wheels, environments and documentation."""
    m = jload(os.path.join(HERE, "docs", "MANIFEST.json"))["docs"]
    for c in A.WAVES[wave]:
        if not A.available(c):
            sys.exit(f"refuse: no wheel is recorded for {c} (pyapi_prepare.py wheels after ...)")
        if A.SPEC[c]["doc"] not in m and not A.STAND_IN:
            sys.exit(f"refuse: no documentation is recorded for {c} (pyapi_docs.py arcadedb after SHA)")
        X.env_of(c)


def system_text(cell):
    s = A.SPEC[cell]
    return SYSTEM_TPL.format(label=s["label"], py=A.PYTHON, lib=s["lib"], timeout=X.RUN_TIMEOUT, docs=docs_text(cell))


def user_text(cell, task):
    body = "Task:\n" + A.task_text(cell, task)
    if task["initial"] in ("seeded", "schema"):
        return A.catalog(cell) + "\n\n" + USAGE + "\n\n" + body
    return body


def extract_script(reply):
    blocks = re.findall(r"```([A-Za-z0-9_+-]*)[ \t]*\n(.*?)```", reply or "", re.S)
    tagged = [b for tag, b in blocks if tag.lower() in ("python", "py", "python3")]
    plain = [b for tag, b in blocks if tag == ""]
    pick = tagged or plain
    return pick[0].strip("\n") + "\n" if pick else None


def feedback_for(v):
    if v["result"] == "no_code":
        return FEEDBACK["no_code"]
    if v["result"] == "timeout":
        return FEEDBACK["timeout"].format(timeout=X.RUN_TIMEOUT)
    if v["result"] == "exception":
        return FEEDBACK["exception"].format(stderr=(v["stderr_tail"] or "(no error output)")[-3000:].strip())
    return FEEDBACK["wrong"]


# ------------------------------------------------------------------------------------------------ episodes and their state
def tasks_by_id():
    seed, tasks = T.build_all()
    return seed, {t["id"]: t for t in tasks}, tasks


def cmd_init(a):
    ensure_ready(a.wave)
    seed, by, tasks = tasks_by_id()
    existing = jsonl(P("episodes.jsonl"))
    have = {e["eid"] for e in existing}
    rows = []
    for m in a.models.split(","):
        for cell in A.WAVES[a.wave]:
            for t in tasks:
                for s in range(1, a.samples + 1):
                    eid = f"{SHORT[m]}.{cell}.{t['id']}.{s}"
                    if eid not in have:
                        rows.append({"eid": eid, "n": len(existing) + len(rows), "model": m, "cell": cell, "task": t["id"], "sample": s, "wave": a.wave})
    append(P("episodes.jsonl"), rows)
    print(f"{len(rows)} episodes added ({len(existing)} before)")


def load_all():
    eps = {e["eid"]: e for e in jsonl(P("episodes.jsonl"))}
    att = jsonl(P("attempts.jsonl"))
    scored = {(r["eid"], r["attempt"]): r for r in jsonl(P("scored.jsonl"))}
    return eps, att, scored


def episode_state(eps, att, scored):
    by = collections.defaultdict(dict)
    for x in att:
        by[x["eid"]][x["attempt"]] = x
    st = {}
    for eid in eps:
        n, hist, closed, awaiting = 0, [], False, 0
        for k in range(1, MAX_ATTEMPTS + 1):
            if k not in by[eid]:
                break
            s = scored.get((eid, k))
            if s is None:
                awaiting = k
                break
            n = k
            hist.append((by[eid][k]["reply"], s.get("feedback")))
            if s["closed"]:
                closed = True
                break
        st[eid] = {"attempts": n, "history": hist, "awaiting_k": awaiting,
                   "status": "closed" if closed or n >= MAX_ATTEMPTS else "awaiting_score" if awaiting else "new" if n == 0 else "open"}
    return st


def request_messages(e, state, by):
    task = by[e["task"]]
    msgs = [{"role": "user", "content": user_text(e["cell"], task)}]
    for reply, fb in state["history"]:
        msgs.append({"role": "assistant", "content": reply if (reply or "").strip() else "(empty reply)"})
        msgs.append({"role": "user", "content": fb})
    return msgs


def request_chars(cell, task):
    return len(system_text(cell)) + len(user_text(cell, task))


# ------------------------------------------------------------------------------------------------ estimates
def scenario_cost(model, n_task_cells, sp):
    """n_task_cells: [(in_chars, ref_chars)] one entry per (cell, task) with ONE sample each. USD at batch prices for that many episodes."""
    tf = OPUS_TOKENIZER if model == "claude-opus-5-5" else 1.0
    tot_in = tot_out = 0.0
    for in_chars, ref_chars in n_task_cells:
        tin = in_chars / CHARS_PER_TOKEN * tf
        tout = min(16000.0, sp["m"] * ref_chars / CHARS_PER_TOKEN + sp["T"])
        share = 1.0
        for rnd in range(1, MAX_ATTEMPTS + 1):
            tot_in += share * (tin + (rnd - 1) * (tout + FEEDBACK_TOKENS))
            tot_out += share * tout
            share *= sp["f1"] if rnd == 1 else sp["f2"]
    return L.usd(model, tot_in, tot_out, batch=True)


def cell_sizes(cells):
    import pyapi_refs as R
    seed, by, tasks = tasks_by_id()
    return {c: [(request_chars(c, t), len(R.build_ref(c, t))) for t in tasks] for c in cells}


def cmd_estimate(a):
    allcells = A.ALL_CELLS
    sizes = cell_sizes(allcells)
    est = {"scenarios": SCEN, "chars_per_token": CHARS_PER_TOKEN, "feedback_tokens": FEEDBACK_TOKENS, "opus_tokenizer_factor": OPUS_TOKENIZER, "samples": SAMPLES,
           "tasks": len(sizes[allcells[0]]), "per_model": {}, "prompt_tokens": {c: round(sum(x[0] for x in v) / len(v) / CHARS_PER_TOKEN) for c, v in sizes.items()},
           "ref_tokens": {c: round(sum(x[1] for x in v) / len(v) / CHARS_PER_TOKEN) for c, v in sizes.items()}}
    for m in MODELS:
        pm = {}
        for sc, sp in SCEN.items():
            cells = {c: round(SAMPLES * scenario_cost(m, sizes[c], sp), 3) for c in allcells}
            pm[sc] = {"cells": cells, "base_wave": round(sum(cells[c] for c in A.WAVES["base"]), 3), "after_wave": round(sum(cells[c] for c in A.WAVES["after"]), 3),
                      "total": round(sum(cells.values()), 3)}
        est["per_model"][m] = pm
    for sc in SCEN:
        est["haiku_sonnet_" + sc] = round(sum(est["per_model"][m][sc]["total"] for m in MODELS[:2]), 3)
        est["all_" + sc] = round(sum(est["per_model"][m][sc]["total"] for m in MODELS), 3)
    jdump(est, os.path.join(HERE, "pyapi_estimate.json"))
    led = ledger_data()
    led["caps"] = {f"pyapi/{m}/*": round(est["per_model"][m]["C"]["total"] * 1.25, 2) for m in MODELS[:2]}
    led["caps"]["pyapi/claude-opus-5-5/*"] = None  # set by opus-check, never before
    led["caps"]["pyapi/canary"] = 0.5
    led["caps"]["pyapi/*"] = PHASE_CAP
    jdump(led, LEDGER)
    print(json.dumps({k: v for k, v in est.items() if k != "per_model"}, indent=1))
    for m in MODELS:
        print(m, {sc: (est["per_model"][m][sc]["base_wave"], est["per_model"][m][sc]["after_wave"], est["per_model"][m][sc]["total"]) for sc in SCEN})


def ledger_data():
    d = jload(LEDGER)
    if d is None:
        d = {"cap_usd": STUDY_CAP, "spent_usd": 0.0, "caps": {}, "entries": [],
             "note": "pyapi fitness study; scopes pyapi/<model>/<wave>/r<k>; the study cap is the working cap of the whole LLM arm"}
        jdump(d, LEDGER)
    return d


def other_spent():
    a = (jload(os.path.join(PG, "ledger.json")) or {}).get("spent_usd", 0.0)
    b = (jload(os.path.join(PG, "ledger5.json")) or {}).get("spent_usd", 0.0)
    return max(OWNER_PRIOR_USD, a + b)


def batch_scope(m, wave, rnd):
    return f"pyapi/{m}/{wave}/r{rnd}"


def est_figures():
    return jload(os.path.join(HERE, "pyapi_estimate.json"))


def batch_expected(model, reqs, by):
    """(expected USD at scenario B, pessimistic USD at scenario C, input tokens planned) of one batch, from the exact request bytes."""
    tf = OPUS_TOKENIZER if model == "claude-opus-5-5" else 1.0
    import pyapi_refs as R
    tin = 0.0
    outs = {"B": 0.0, "C": 0.0}
    for r in reqs:
        chars = len(r["system"]) + sum(len(x["content"]) for x in r["messages"])
        tin += chars / CHARS_PER_TOKEN * tf
        ref = len(R.build_ref(r["cell"], by[r["task"]])) / CHARS_PER_TOKEN
        for sc in outs:
            outs[sc] += min(16000.0, SCEN[sc]["m"] * ref + SCEN[sc]["T"])
    return L.usd(model, tin, outs["B"]), L.usd(model, tin, outs["C"]), tin


# ------------------------------------------------------------------------------------------------ plan, submit, wait
def build_requests(model, wave, rnd, max_sample=None):
    eps, att, scored = load_all()
    st = episode_state(eps, att, scored)
    seed, by, tasks = tasks_by_id()
    reqs = []
    for eid, e in eps.items():
        if e["model"] != model or e["wave"] != wave or st[eid]["attempts"] != rnd - 1 or st[eid]["status"] not in ("new", "open"):
            continue
        if max_sample and e["sample"] > max_sample:
            continue
        reqs.append({"custom_id": f"e{e['n']:06d}r{rnd}", "eid": eid, "cell": e["cell"], "task": e["task"], "model": model, "system": system_text(e["cell"]),
                     "messages": request_messages(e, st[eid], by)})
    return reqs, by, st, eps


def cmd_plan(a, quiet=False):
    reqs, by, st, eps = build_requests(a.model, a.wave, a.round, getattr(a, "max_sample", None))
    exp, pess, tin = batch_expected(a.model, reqs, by)
    if not quiet:
        print(f"plan {a.wave} {SHORT[a.model]} round {a.round}: {len(reqs)} requests, input about {tin:,.0f} tokens, expected {exp:.3f} USD, pessimistic {pess:.3f} USD (batch prices)")
    return reqs, exp, pess, by


def make_client():
    import anthropic
    return anthropic.Anthropic(max_retries=4, timeout=300.0)


def submit_batch(client, reqs):
    from anthropic.types.message_create_params import MessageCreateParamsNonStreaming
    from anthropic.types.messages.batch_create_params import Request
    b = client.messages.batches.create(requests=[Request(custom_id=r["custom_id"], params=MessageCreateParamsNonStreaming(
        model=r["model"], system=r["system"], messages=r["messages"], **L.PARAMS)) for r in reqs])
    import anthropic
    return b.id, anthropic.__version__


def collect_batch(client, batch_id):
    b = client.messages.batches.retrieve(batch_id)
    if b.processing_status != "ended":
        c = b.request_counts
        print(f"not ended: processing {c.processing}, succeeded {c.succeeded}, errored {c.errored}", flush=True)
        return None
    out = []
    for res in client.messages.batches.results(batch_id):
        rec = {"custom_id": res.custom_id, "result_type": res.result.type, "text": "", "stop_reason": None, "usage": None, "error": None}
        if res.result.type == "succeeded":
            m = res.result.message
            rec["text"] = "".join(x.text for x in m.content if x.type == "text")
            rec["stop_reason"] = m.stop_reason
            rec["usage"] = m.usage.model_dump()
        elif res.result.type == "errored":
            rec["error"] = res.result.error.type
        out.append(rec)
    return out


def guard(model, scope, pess):
    led = L.Ledger(LEDGER)
    if model == MODELS[2]:
        ok, why, _ = opus_rule()
        if not ok:
            sys.exit(f"refuse: the stop rule for {model} says DROP: {why}")
    caps = {k: v for k, v in led.d.get("caps", {}).items() if v is not None}
    if model == MODELS[2]:
        caps[f"pyapi/{MODELS[2]}/*"] = opus_cap()
    return led.check(scope, pess, caps, STUDY_CAP - other_spent())


def cmd_submit(a, client=None):
    reqs, exp, pess, by = cmd_plan(a)
    if not reqs:
        print("nothing to submit")
        return None
    man = jload(P("manifest.json"), {"batches": {}})
    key = f"{a.wave}/{SHORT[a.model]}/r{a.round}"
    pending = man["batches"].get(key)
    if pending and not pending.get("collected"):
        sys.exit(f"a batch for {key} exists and is not collected: {pending['id']}")
    info = guard(a.model, batch_scope(a.model, a.wave, a.round), pess)
    print(f"guard ok: pessimistic {pess:.3f}, other arms spent about {other_spent():.2f}, this study spent {info['study_spent']:.3f}")
    if getattr(a, "dry_run", False):
        print(f"dry run: {len(reqs)} requests would be sent; nothing sent")
        return None
    client = client or make_client()
    bid, ver = submit_batch(client, reqs)
    man["batches"][key] = {"id": bid, "n": len(reqs), "est_expected_usd": round(exp, 4), "created": time.time(), "collected": False,
                           "custom": {r["custom_id"]: r["eid"] for r in reqs}}
    man["anthropic_sdk"] = ver
    jdump(man, P("manifest.json"))
    print(f"batch {bid} submitted for {key}: {len(reqs)} requests")
    return bid


def ingest(a, man, key, results):
    b = man["batches"][key]
    errs = jsonl(P("api-errors.jsonl"))
    cnt = collections.Counter((x["eid"], x["round"]) for x in errs)
    rows, tin, tout = [], 0, 0
    for r in results:
        eid = b["custom"][r["custom_id"]]
        if r["result_type"] != "succeeded" and cnt[(eid, a.round)] < 2:
            append(P("api-errors.jsonl"), [{"eid": eid, "round": a.round, "result_type": r["result_type"], "error": r["error"], "batch": b["id"]}])
            continue  # redone by the next plan of this round (at most twice)
        if r["usage"]:
            tin += r["usage"]["input_tokens"] + r["usage"].get("cache_creation_input_tokens", 0) + r["usage"].get("cache_read_input_tokens", 0)
            tout += r["usage"]["output_tokens"]
        rows.append({"eid": eid, "attempt": a.round, "reply": r["text"], "stop_reason": r["stop_reason"], "usage": r["usage"], "result_type": r["result_type"],
                     "error": r["error"], "batch": b["id"]})
    append(P("attempts.jsonl"), rows)
    usd = L.usd(a.model, tin, tout)
    led = L.Ledger(LEDGER)
    led.record(batch_scope(a.model, a.wave, a.round), a.model, b["id"], len(results), tin, tout, usd, est_expected_usd=b["est_expected_usd"], n_requests=b["n"],
               wave=a.wave, round=a.round)
    b["collected"], b["measured_usd"] = True, round(usd, 4)
    jdump(man, P("manifest.json"))
    ratio = usd / b["est_expected_usd"] if b["est_expected_usd"] else 0.0
    print(f"{key}: {len(results)} results, input {tin}, output {tout}, {usd:.4f} USD against expected {b['est_expected_usd']:.4f} (ratio {ratio:.2f}); "
          f"this study {led.spent('pyapi/*'):.4f} of {PHASE_CAP}")
    return ratio <= OVERSHOOT


def cmd_wait(a, client=None, poll=45):
    man = jload(P("manifest.json"))
    key = f"{a.wave}/{SHORT[a.model]}/r{a.round}"
    if not man or key not in man["batches"]:
        sys.exit(f"no batch for {key}")
    if man["batches"][key].get("collected"):
        print(f"{key} is already collected")
        return True
    client = client or make_client()
    deadline = time.time() + 6 * 3600
    while time.time() < deadline:
        try:
            res = collect_batch(client, man["batches"][key]["id"])
            if res is not None:
                return ingest(a, man, key, res)
        except SystemExit:
            raise
        except Exception as e:  # noqa: BLE001  (a flaky network: try again)
            print("retry after", type(e).__name__, str(e)[:100], flush=True)
        time.sleep(poll)
    sys.exit("deadline: the batch did not end in 6 hours")


# ------------------------------------------------------------------------------------------------ scoring
def cmd_score(a, workers=3):
    eps, att, scored = load_all()
    seed, by, tasks = tasks_by_id()
    new = [x for x in att if x["attempt"] == a.round and eps[x["eid"]]["model"] == a.model and eps[x["eid"]]["wave"] == a.wave and (x["eid"], x["attempt"]) not in scored]
    if not new:
        print("nothing new to score")
        return []
    lo, hi = a.cpus.split("-")
    os.sched_setaffinity(0, set(range(int(lo), int(hi) + 1)))
    os.nice(19 - os.nice(0))

    def work(x):
        e = eps[x["eid"]]
        task = by[e["task"]]
        failed = x["result_type"] != "succeeded" or x["stop_reason"] in ("refusal", "max_tokens") or not (x["reply"] or "").strip()
        script = None if failed else extract_script(x["reply"])
        if script is None:
            v = {"result": "no_code", "error_type": None, "error_sig": None, "stderr_tail": "", "stdout_tail": "", "state_ok": None, "answers_ok": None,
                 "state_strict_ok": None, "diff": None, "answers": [], "ms": 0, "timed_out": False, "runs": []}
        else:
            v = X.score_script(e["cell"], task, script, seed)
        r = {"eid": x["eid"], "attempt": x["attempt"], "model": e["model"], "cell": e["cell"], "task": e["task"], "family": task["family"], "sample": e["sample"],
             "wave": e["wave"], "stop_reason": x["stop_reason"], "usage": x["usage"], "failed_generation": failed, "script_lines": len(script.splitlines()) if script else 0,
             **{k: v[k] for k in ("result", "error_type", "error_sig", "state_ok", "state_strict_ok", "answers_ok", "diff", "answers", "ms", "timed_out")}}
        r["closed"] = r["result"] == "correct" or r["attempt"] >= MAX_ATTEMPTS
        r["feedback"] = None if r["closed"] else feedback_for(v)
        r["stderr_tail"] = (v["stderr_tail"] or "")[-1500:] if r["result"] == "exception" else ""
        return r

    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        recs = list(ex.map(work, new))
    append(P("scored.jsonl"), recs)
    print(f"scored {len(recs)} attempts of {a.wave} {SHORT[a.model]} round {a.round}:", dict(collections.Counter(r["result"] for r in recs)))
    return recs


def cmd_chain(a, client=None, poll=45):
    for rnd in range(1, MAX_ATTEMPTS + 1):
        a.round = rnd
        man = jload(P("manifest.json"), {"batches": {}})
        key = f"{a.wave}/{SHORT[a.model]}/r{rnd}"
        if man["batches"].get(key, {}).get("collected"):
            cmd_score(a)  # resume: a collected batch whose attempts were not scored yet (idempotent, "nothing new to score" otherwise)
        reqs, _, _, _ = cmd_plan(a, quiet=True)
        if not reqs:
            print(f"round {rnd}: nothing open")
            continue  # resume: an earlier round may be finished while a later one still has open episodes
        if key not in man["batches"] or man["batches"][key].get("collected"):
            if cmd_submit(a, client) is None and not man["batches"].get(key):
                sys.exit("nothing was submitted")
        if not cmd_wait(a, client, poll):
            sys.exit(f"STOP: round {rnd} cost more than {OVERSHOOT} times its estimate; nothing further is submitted until the owner reads this (Opus is dropped by the rule)")
        cmd_score(a)
    print(f"chain of {a.model} {a.wave} done")


# ------------------------------------------------------------------------------------------------ the stop rule for Opus
def opus_cap():
    est = est_figures()
    return round(est["per_model"][MODELS[2]]["C"]["total"] * 1.25, 2)


def opus_rule(wave=None):
    """(allowed, reason, details). Opus runs only if (1) every Haiku and Sonnet episode of the wave(s) that started is closed, (2) no Haiku or Sonnet batch cost
    more than 25 percent above its estimate, (3) the ledger plus the Sonnet token counts priced at Opus prices with a 25 percent margin stay under the caps,
    and (4) no Opus batch already run cost more than 25 percent above its estimate."""
    eps, att, scored = load_all()
    st = episode_state(eps, att, scored)
    led = L.Ledger(LEDGER)
    man = jload(P("manifest.json"), {"batches": {}})
    det = {}
    waves = sorted({e["wave"] for e in eps.values() if e["model"] == MODELS[2]} | ({wave} if wave else set())) or ["base"]
    for w in waves:
        for m in MODELS[:2]:
            es = [eid for eid, e in eps.items() if e["model"] == m and e["wave"] == w]
            if not es:
                return False, f"no episodes of {m} in wave {w}", det
            open_ = [eid for eid in es if st[eid]["status"] != "closed"]
            if open_:
                return False, f"{len(open_)} episodes of {m} in wave {w} are not closed", det
    for key, b in man["batches"].items():
        if b.get("collected") and b["est_expected_usd"] and b["measured_usd"] > OVERSHOOT * b["est_expected_usd"]:
            return False, f"batch {key} cost {b['measured_usd']:.2f} USD, more than 1.25 times its estimate {b['est_expected_usd']:.2f}", det
    proj = 0.0
    for e in led.d["entries"]:
        if e["model"] == MODELS[1]:
            proj += L.usd(MODELS[2], e["input_tokens"] * OPUS_TOKENIZER, e["output_tokens"])
    opus_spent = led.spent(f"pyapi/{MODELS[2]}/*")
    total = led.spent("pyapi/*") + OVERSHOOT * max(0.0, proj - opus_spent)
    det.update({"opus_projected_usd_from_sonnet_tokens": round(proj, 3), "opus_spent_usd": round(opus_spent, 3), "ledger_spent_usd": round(led.spent("pyapi/*"), 3),
                "projected_total_usd": round(total, 3), "phase_cap_usd": PHASE_CAP, "other_arms_spent_usd": round(other_spent(), 2)})
    if total > PHASE_CAP:
        return False, f"ledger {led.spent('pyapi/*'):.2f} + 1.25 x projected Opus {proj:.2f} = {total:.2f} > phase cap {PHASE_CAP}", det
    if other_spent() + total > STUDY_CAP:
        return False, f"other arms {other_spent():.2f} + {total:.2f} > study cap {STUDY_CAP}", det
    return True, f"projected total {total:.2f} USD <= {PHASE_CAP}", det


def cmd_opus_check(a):
    ok, why, det = opus_rule(a.wave)
    print(json.dumps(det, indent=1))
    print(("ALLOW: " if ok else "DROP: ") + why)


# ------------------------------------------------------------------------------------------------ the canary
def cmd_canary(a, client=None):
    seed, by, tasks = tasks_by_id()
    reqs = []
    for i, (cell, tid) in enumerate((("sqlite3", "R1"), ("ladybug", "Q1"), ("arcadedb-before", "R3"))):
        reqs.append({"custom_id": f"c{i}", "eid": f"canary.{cell}.{tid}", "cell": cell, "task": tid, "model": a.model, "system": system_text(cell),
                     "messages": [{"role": "user", "content": user_text(cell, by[tid])}]})
    exp, pess, tin = batch_expected(a.model, reqs, by)
    guard(a.model, "pyapi/canary", pess)
    print(f"canary: {len(reqs)} requests, expected {exp:.4f} USD, pessimistic {pess:.4f} USD, input about {tin:,.0f} tokens")
    if a.dry_run:
        print("dry run: nothing sent")
        return
    client = client or make_client()
    bid, _ = submit_batch(client, reqs)
    print("canary batch", bid)
    while True:
        res = collect_batch(client, bid)
        if res is not None:
            break
        time.sleep(30)
    tin = sum(r["usage"]["input_tokens"] for r in res if r["usage"])
    tout = sum(r["usage"]["output_tokens"] for r in res if r["usage"])
    led = L.Ledger(LEDGER)
    led.record("pyapi/canary", a.model, bid, len(res), tin, tout, L.usd(a.model, tin, tout), canary=True)
    for r in sorted(res, key=lambda x: x["custom_id"]):
        c = reqs[int(r["custom_id"][1:])]
        script = extract_script(r["text"])
        v = X.score_script(c["cell"], by[c["task"]], script, seed) if script else {"result": "no_code"}
        print(r["custom_id"], c["cell"], c["task"], r["result_type"], r["stop_reason"], r["usage"] and (r["usage"]["input_tokens"], r["usage"]["output_tokens"]), "->", v["result"])
        append(P("canary.jsonl"), [{"custom_id": r["custom_id"], "cell": c["cell"], "task": c["task"], "reply": r["text"], "usage": r["usage"], "result": v["result"]}])
    if any(r["result_type"] != "succeeded" for r in res):
        sys.exit("the canary did not succeed for every request: nothing further is submitted")


# ------------------------------------------------------------------------------------------------ tables
def boot_ci(per_task, n=2000, seed=11):
    rng = random.Random(seed)
    tids = list(per_task)
    vals = []
    for _ in range(n):
        s = [per_task[rng.choice(tids)] for _ in tids]
        vals.append(sum(x[0] for x in s) / max(1, sum(x[1] for x in s)))
    vals.sort()
    return vals[int(0.025 * n)], vals[int(0.975 * n) - 1]


def episode_rows(scored):
    """One row per episode: first-try success, success within k attempts, attempts used."""
    by = collections.defaultdict(list)
    for r in scored:
        by[r["eid"]].append(r)
    out = []
    for eid, rs in by.items():
        rs.sort(key=lambda r: r["attempt"])
        first_ok = next((r["attempt"] for r in rs if r["result"] == "correct"), None)
        r0 = rs[0]
        out.append({"eid": eid, "model": r0["model"], "cell": r0["cell"], "task": r0["task"], "family": r0["family"], "wave": r0["wave"], "ok_at": first_ok,
                    "closed": rs[-1]["closed"], "attempts": len(rs), "results": [r["result"] for r in rs]})
    return out


def table(scored, attempts_usage=None):
    eps = episode_rows(scored)
    lines = []
    by = collections.defaultdict(list)
    for e in eps:
        by[(e["model"], e["cell"])].append(e)
    lines.append("| model | arm | episodes | first try (Wilson 95%) | task bootstrap 95% | within 2 attempts | within 3 | within 4 (after repair) | attempts per episode (failures count 4) | scripts that raised | wrong store or answer | timeouts | no code |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for (m, c), es in sorted(by.items()):
        n = len(es)
        pt = collections.defaultdict(lambda: [0, 0])
        for e in es:
            pt[e["task"]][0] += e["ok_at"] == 1
            pt[e["task"]][1] += 1
        lo, hi = boot_ci(pt)
        att = [r for r in scored if r["model"] == m and r["cell"] == c]
        cnt = collections.Counter(r["result"] for r in att)
        wrong = cnt["wrong_state"] + cnt["wrong_answer"] + cnt["wrong_both"]
        used = sum((e["ok_at"] or MAX_ATTEMPTS) for e in es) / n
        lines.append(f"| {m} | {c} | {n} | {pct(sum(e['ok_at'] == 1 for e in es), n)} | [{100 * lo:.1f}, {100 * hi:.1f}] | "
                     f"{pct(sum(bool(e['ok_at']) and e['ok_at'] <= 2 for e in es), n)} | {pct(sum(bool(e['ok_at']) and e['ok_at'] <= 3 for e in es), n)} | "
                     f"{pct(sum(bool(e['ok_at']) for e in es), n)} | {used:.2f} | {cnt['exception']}/{len(att)} | {wrong}/{len(att)} | {cnt['timeout']} | {cnt['no_code']} |")
    fam = collections.defaultdict(lambda: [0, 0])
    for e in eps:
        for k, ok in (("first", e["ok_at"] == 1), ("final", bool(e["ok_at"]))):
            fam[(e["model"], e["cell"], e["family"], k)][0] += ok
            fam[(e["model"], e["cell"], e["family"], k)][1] += 1
    fams = T.FAMILIES
    for k, title in (("first", "First-try success per family (Wilson 95%)"), ("final", "Success within 4 attempts per family (Wilson 95%)")):
        lines.append(f"\n{title}\n\n| model | arm | " + " | ".join(fams) + " |\n|---|---|" + "---|" * len(fams))
        for (m, c) in sorted(by):
            lines.append(f"| {m} | {c} | " + " | ".join(pct(*fam[(m, c, f, k)]) if fam[(m, c, f, k)][1] else "-" for f in fams) + " |")
    for m in sorted({k[0] for k in by}):
        cells = sorted({k[1] for k in by if k[0] == m}, key=A.ALL_CELLS.index)
        lines.append(f"\nPer task, {m}: first-try successes / successes within 4 attempts, of the samples of the task\n\n| task | " + " | ".join(cells) + " |\n|---|" + "---|" * len(cells))
        pt = collections.defaultdict(lambda: [0, 0, 0])
        for e in eps:
            if e["model"] == m:
                x = pt[(e["task"], e["cell"])]
                x[0] += e["ok_at"] == 1
                x[1] += bool(e["ok_at"])
                x[2] += 1
        for t in sorted({k[0] for k in pt}, key=lambda t: [tt["id"] for tt in T.build_all()[1]].index(t)):
            lines.append(f"| {t} | " + " | ".join(f"{pt[(t, c)][0]}/{pt[(t, c)][1]} of {pt[(t, c)][2]}" if (t, c) in pt else "-" for c in cells) + " |")
    ec = collections.Counter()
    for r in scored:
        if r["result"] == "exception":
            ec[(r["model"], r["cell"], r["error_sig"] or "(no exception line)")] += 1
    lines.append("\nError classes of the scripts that raised (type and message with numbers replaced by N; the 6 most frequent per model and arm)\n\n| model | arm | error | attempts |\n|---|---|---|---|")
    per = collections.defaultdict(list)
    for (m, c, sig), n in ec.items():
        per[(m, c)].append((n, sig))
    for (m, c), xs in sorted(per.items()):
        for n, sig in sorted(xs, reverse=True)[:6]:
            lines.append(f"| {m} | {c} | `{sig[:110]}` | {n} |")
    tok = collections.defaultdict(lambda: [0, 0, 0])
    for r in scored:
        if r["usage"]:
            t = tok[(r["model"], r["cell"])]
            t[0] += r["usage"]["input_tokens"]
            t[1] += r["usage"]["output_tokens"]
            t[2] += 1
    lines.append("\nTokens and cost per model and arm (batch prices)\n\n| model | arm | requests | input tokens | output tokens | USD | USD per episode |\n|---|---|---|---|---|---|---|")
    for (m, c), (ti, to, n) in sorted(tok.items()):
        usd = L.usd(m, ti, to)
        lines.append(f"| {m} | {c} | {n} | {ti} | {to} | {usd:.4f} | {usd / len(by[(m, c)]):.4f} |")
    lines.append("\nBefore against after, per model and package (paired over tasks: difference of the share of episodes that succeed, with a 95% bootstrap interval over tasks)\n\n| model | package | measure | before | after | difference [95%] |\n|---|---|---|---|---|---|")
    for m in MODELS:
        for pkg in ("arcadedb", "arcadedb-jvm"):
            b, af = by.get((m, f"{pkg}-before")), by.get((m, f"{pkg}-after"))
            if not b or not af:
                continue
            for name, fn in (("first try", lambda e: e["ok_at"] == 1), ("within 4", lambda e: bool(e["ok_at"]))):
                tb, ta = collections.defaultdict(list), collections.defaultdict(list)
                for e in b:
                    tb[e["task"]].append(fn(e))
                for e in af:
                    ta[e["task"]].append(fn(e))
                tasks_ = sorted(set(tb) & set(ta))
                rng = random.Random(7)
                diffs = []
                for _ in range(2000):
                    pick = [rng.choice(tasks_) for _ in tasks_]
                    diffs.append(sum(sum(ta[t]) / len(ta[t]) - sum(tb[t]) / len(tb[t]) for t in pick) / len(pick))
                diffs.sort()
                db_ = sum(sum(v) / len(v) for v in tb.values()) / len(tb)
                da_ = sum(sum(v) / len(v) for v in ta.values()) / len(ta)
                lines.append(f"| {m} | {pkg} | {name} | {100 * db_:.1f}% | {100 * da_:.1f}% | {100 * (da_ - db_):+.1f} [{100 * diffs[int(0.025 * 2000)]:+.1f}, {100 * diffs[int(0.975 * 2000) - 1]:+.1f}] |")
    return "\n".join(lines)


def cmd_table(a):
    scored = jsonl(P(a.file))
    txt = table(scored)
    open(P("table-" + a.file.replace(".jsonl", ".md")), "w").write(txt + "\n")
    print(txt)


# ------------------------------------------------------------------------------------------------ the dry run: a stub model over a mock transport under the real SDK client
DEFECTS = ["strict_bare", "forgot_commit", "syntax", "wrong_table", "prose_only", "wrong_answer", "forgot_close", "timeout_loop"]


class Stub:
    """Scripted model. The reply of an episode is its reference script, with a defect injected into some first attempts and some repairs;
    the transport is httpx2.MockTransport under the real SDK client, so the real request builder, the batch endpoints and the result parser run."""

    def __init__(self, run):
        self.eps = {f"e{e['n']:06d}": e for e in jsonl(os.path.join(run, "episodes.jsonl"))}
        self.batches, self.polls, self.nb = {}, collections.Counter(), 0
        self.seed, self.by, _ = tasks_by_id()

    def defect_for(self, e, rnd):
        h = int(hashlib.sha256(f"{e['eid']}|{rnd}".encode()).hexdigest(), 16)
        if rnd == 1:
            return DEFECTS[h % len(DEFECTS)] if h % 5 < 2 else None  # 40 percent of first attempts
        return DEFECTS[h % len(DEFECTS)] if h % 7 == 0 else None  # about 14 percent of repairs repeat a defect

    def reply(self, e, rnd):
        import pyapi_refs as R
        task, cell = self.by[e["task"]], e["cell"]
        src = R.build_ref(cell, task)
        d = self.defect_for(e, rnd)
        if d == "strict_bare" and A.SPEC[cell]["family"] == "adb" and "with db.transaction():\n" in src and e["task"] not in ("S1", "S2", "S4"):
            src = src.replace("with db.transaction():\n", "if True:\n")  # writes outside a transaction: raises on the strict default of the "before" build
        elif d == "forgot_commit" and "con.commit()" in src:
            src = src.replace("con.commit()\ncon.close()", "con.close()")
        elif d == "syntax":
            src = src.replace("import ", "imprt ", 1)
        elif d == "wrong_table":
            src = src.replace("Memory", "Memories", 1)
        elif d == "wrong_answer" and "ANSWER:" in src:
            src = src.replace('"ANSWER:"', '"ANSWER: 0 #"', 1)
        elif d == "timeout_loop":
            src = "while True:\n    pass\n"
        elif d == "prose_only":
            return "I would open the store and run the statements of the task; here is the idea in words only."
        return f"Here is the script.\n\n```python\n{src}```\n"

    def handle(self, request):
        import httpx2 as httpx
        path = request.url.path
        if request.method == "POST" and path.endswith("/messages/batches"):
            body = json.loads(request.content)
            self.nb += 1
            bid = f"msgbatch_stub{self.nb}"
            results = []
            for r in body["requests"]:
                p = r["params"]
                cid = r["custom_id"]
                e = self.eps[cid.split("r")[0]] if not cid.startswith("c") else None
                chars = len(json.dumps(p.get("system", ""))) + sum(len(m["content"]) for m in p["messages"])
                if e is None:  # canary id: not used by the dry run
                    continue
                rnd = int(cid.split("r")[1])
                text = self.reply(e, rnd)
                usage = {"input_tokens": int(chars / 2.0), "output_tokens": int(len(text) / 2.0), "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0}
                results.append({"custom_id": cid, "result": {"type": "succeeded", "message": {
                    "id": f"msg_{cid}", "type": "message", "role": "assistant", "model": p["model"], "content": [{"type": "text", "text": text}],
                    "stop_reason": "end_turn", "stop_sequence": None, "usage": usage}}})
            self.batches[bid] = results
            return httpx.Response(200, json=self.batch_json(bid, "in_progress"))
        m = re.search(r"/messages/batches/([^/]+)(/results)?$", path)
        if request.method == "GET" and m:
            bid = m.group(1)
            if m.group(2):
                content = "\n".join(json.dumps(x) for x in self.batches[bid]).encode()
                return httpx.Response(200, content=content, headers={"content-type": "application/binary"})
            self.polls[bid] += 1
            return httpx.Response(200, json=self.batch_json(bid, "in_progress" if self.polls[bid] == 1 else "ended"))
        return httpx.Response(404, json={"type": "error", "error": {"type": "not_found_error", "message": path}})

    def batch_json(self, bid, status):
        n = len(self.batches[bid])
        done = status == "ended"
        return {"id": bid, "type": "message_batch", "processing_status": status,
                "request_counts": {"processing": 0 if done else n, "succeeded": n if done else 0, "errored": 0, "canceled": 0, "expired": 0},
                "ended_at": "2026-11-25T01:00:00Z" if done else None, "created_at": "2026-11-25T00:00:00Z", "expires_at": "2026-11-26T00:00:00Z",
                "cancel_initiated_at": None, "archived_at": None, "results_url": f"https://stub.invalid/v1/messages/batches/{bid}/results" if done else None}


def stub_client(stub):
    import anthropic
    import httpx2 as httpx
    return anthropic.Anthropic(api_key="stub-not-a-key", http_client=httpx.Client(transport=httpx.MockTransport(stub.handle)), max_retries=0)


def cmd_dry(a):
    global RUN, LEDGER
    if not A.STAND_IN:
        sys.exit("run the dry run with PYAPI_AFTER_STAND_IN=1 (pyapi.sh dry): the after cells run on the before wheels")
    RUN = os.path.expanduser("~/build-scratch/pyapi-fitness/dry")
    LEDGER = os.path.join(RUN, "ledger.json")
    import shutil
    shutil.rmtree(RUN, ignore_errors=True)
    os.makedirs(RUN)
    jdump({"cap_usd": STUDY_CAP, "spent_usd": 0.0, "caps": {"pyapi/*": PHASE_CAP, f"pyapi/{MODELS[0]}/*": 10.0}, "entries": []}, LEDGER)
    ns = argparse.Namespace(models=MODELS[0], wave="base", samples=a.samples, cpus=a.cpus, dry_run=False, max_sample=None)
    for wave in ("base", "after"):
        ns.wave = wave
        cmd_init(ns)
    stub = Stub(RUN)
    client = stub_client(stub)
    for wave in ("base", "after"):
        ns = argparse.Namespace(model=MODELS[0], wave=wave, cpus=a.cpus, dry_run=False, max_sample=None, round=1)
        cmd_chain(ns, client=client, poll=0)
    scored = jsonl(P("scored.jsonl"))
    eps = episode_rows(scored)
    print(f"\ndry run: {len(eps)} episodes, {len(scored)} scored attempts, results {dict(collections.Counter(r['result'] for r in scored))}")
    by = collections.defaultdict(lambda: collections.Counter())
    for e in eps:
        by[e["cell"]]["first"] += e["ok_at"] == 1
        by[e["cell"]]["final"] += bool(e["ok_at"])
        by[e["cell"]]["n"] += 1
    for c, k in by.items():
        print(f"  {c}: first try {k['first']} of {k['n']}, within 4 attempts {k['final']} of {k['n']}")
    mism = []
    exp_class = collections.Counter()
    for eid, ee in ((x["eid"], x) for x in jsonl(P("episodes.jsonl"))):
        for r in [x for x in scored if x["eid"] == eid]:
            d = stub.defect_for(ee, r["attempt"])
            want = {"syntax": "exception", "prose_only": "no_code", "timeout_loop": "timeout"}.get(d)
            if want and r["result"] != want:
                mism.append((eid, r["attempt"], d, r["result"]))
            if d:
                exp_class[(d, r["result"])] += 1
    print("injected defect against the verdict:", dict(exp_class))
    print(f"misclassified (a defect whose verdict is fixed): {len(mism)}", mism[:5])
    # the request bytes the stub saw equal the estimate's request sizes (the estimate uses chars/2)
    att = jsonl(P("attempts.jsonl"))
    r1 = [x for x in att if x["attempt"] == 1]
    seed, by_task, _ = tasks_by_id()
    bad = 0
    for x in r1:
        ee = next(e for e in stub.eps.values() if e["eid"] == x["eid"])
        want = len(json.dumps(system_text(ee["cell"]))) + len(user_text(ee["cell"], by_task[ee["task"]]))
        if abs(x["usage"]["input_tokens"] - want / 2.0) > 8:
            bad += 1
    print(f"request sizes: {len(r1)} first attempts, {bad} differ from the estimate's size by more than 8 tokens")
    # the writes-outside-a-transaction defect on the strict "before" builds must raise "Transaction not begun"
    sb = [(r, stub.defect_for(next(e for e in stub.eps.values() if e["eid"] == r["eid"]), r["attempt"])) for r in scored]
    sb = [r for r, d in sb if d == "strict_bare" and r["cell"] in ("arcadedb-before", "arcadedb-jvm-before") and not by_task[r["task"]]["read_only"] and r["task"] not in ("S1", "S2", "S4")]
    import anthropic
    summary = {"episodes": len(eps), "attempts": len(scored), "verdicts": dict(collections.Counter(r["result"] for r in scored)),
               "cells": {c: {"first": int(k["first"]), "final": int(k["final"]), "n": int(k["n"])} for c, k in by.items()}, "misclassified": len(mism), "size_mismatch": bad,
               "size_checked": len(r1), "sdk": anthropic.__version__, "ledger_usd": round(L.Ledger(LEDGER).spent("pyapi/*"), 4),
               "strict_bare": {"n": len(sb), "raised": sum(1 for r in sb if r["result"] == "exception" and "Transaction not begun" in r["stderr_tail"])},
               "injected": {f"{d}->{v}": n for (d, v), n in exp_class.items()}}
    jdump(summary, os.path.join(HERE, "pyapi_dry_summary.json"))
    print(table(scored)[:3000])
    sys.stdout.flush()
    os._exit(0)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("init", "plan", "submit", "wait", "score", "chain", "canary", "estimate", "opus-check", "table", "dry"):
        p = sub.add_parser(name)
        p.add_argument("--model")
        p.add_argument("--models", default=",".join(MODELS[:2]))
        p.add_argument("--wave", default="base", choices=["base", "after"])
        p.add_argument("--round", type=int, default=1)
        p.add_argument("--samples", type=int, default=SAMPLES)
        p.add_argument("--max-sample", type=int, default=None)
        p.add_argument("--cpus", default="12-15")
        p.add_argument("--file", default="scored.jsonl")
        p.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    {"init": cmd_init, "plan": cmd_plan, "submit": cmd_submit, "wait": cmd_wait, "score": cmd_score, "chain": cmd_chain, "canary": cmd_canary,
     "estimate": cmd_estimate, "opus-check": cmd_opus_check, "table": cmd_table, "dry": cmd_dry}[a.cmd](a)


if __name__ == "__main__":
    main()
