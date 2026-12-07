"""Writes POST-result-page.md (public, plan A). Every number is computed here from the committed copy of the run (results/*.gz), the finished study's run files,
the ledger, the registered estimate, verify.json and git; none is typed. Checked like the other public texts (dashes, private paths, key file name, "we", "owner").
  uv run --no-project --python 3.12 python pyapi_page_result.py      (no model call, no key, no network)
"""
import collections
import datetime
import gzip
import json
import os
import re
import subprocess
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pyapi_page_run as P  # noqa: E402
import pyapi_page_errors as ERR  # noqa: E402
import pyapi_make_post as POST  # noqa: E402

R = P.R
TITLE = "# Result: one page of SQL differences in the ArcadeDB Python documentation"
PREREG_COMMIT = "c4bcfb5a6"
MODELS = P.MODELS
M = {m: f"`{m}`" for m in MODELS}


def load(base, name):
    with gzip.open(os.path.join(base, "results", name + ".gz"), "rt", encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def table(head, rows):
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(str(x) for x in r) + " |" for r in rows])


def delete_form(attempt, rec):
    if rec["result"] != "exception" or ERR.kind(rec["error_sig"], rec["stderr_tail"]) != "parse":
        return False
    s = (ERR.failing_statement(ERR.script_of(attempt["reply"]), rec["stderr_tail"]) or "").upper()
    return bool(re.match(r"DELETE\s+(VERTEX\s+(?!FROM\b)|EDGE\b|FROM\s+\w+\s+FROM\b)", s))


def build():
    page_sc, page_att = load(HERE, "scored.jsonl"), {(a["eid"], a["attempt"]): a for a in load(HERE, "attempts.jsonl")}
    after_sc = P.after_data()
    after_att = {(a["eid"], a["attempt"]): a for a in load(P.FIT, "attempts.jsonl")}
    est = json.load(open(os.path.join(HERE, "pyapi_page_estimate.json")))
    led = json.load(open(os.path.join(HERE, "pyapi_page_ledger.json")))
    ver = json.load(open(os.path.join(HERE, "verify.json")))
    with gzip.open(os.path.join(HERE, "results", "manifest.json.gz"), "rt") as f:
        man = json.load(f)
    with gzip.open(os.path.join(HERE, "results", "table-page.md.gz"), "rt") as f:
        run_table = f.read()
    cmp_txt = P.compare_rows(page_sc, after_sc)
    assert run_table.startswith(cmp_txt), "the recomputed comparisons differ from the table of the run"
    rows = {}
    for line in cmp_txt.splitlines()[2:]:
        c = [x.strip() for x in line.strip("|").split("|")]
        rows[(c[0], c[1], c[2], c[3])] = {"after": c[4], "page": c[5], "diff": c[6], "reading": c[7]}
    when = subprocess.run(["git", "-C", HERE, "log", "-1", "--format=%cI", PREREG_COMMIT], capture_output=True, text=True, check=True).stdout.strip()
    first_call = datetime.datetime.fromtimestamp(min(b["created"] for b in man["batches"].values()), datetime.timezone.utc)
    assert datetime.datetime.fromisoformat(when) < first_call, "the pre-registration is not older than the first call"
    assert all(b["collected"] for b in man["batches"].values())
    eps = {k: R.episode_rows(v) for k, v in (("after", after_sc), ("page", page_sc))}
    n = {m: sum(1 for e in eps["page"] if e["model"] == m) for m in MODELS}
    assert all(sum(1 for e in eps["after"] if e["model"] == m) == n[m] for m in MODELS) and all(e["closed"] for v in eps.values() for e in v)

    def lo_hi(m, label="all 34", pk="both", measure="first try"):
        x = re.search(r"\[([+-][\d.]+), ([+-][\d.]+)\]", rows[(m, label, pk, measure)]["diff"])
        return float(x.group(1)), float(x.group(2))

    up = [m for m in MODELS if lo_hi(m)[0] > 0]
    down = [m for m in MODELS if lo_hi(m)[1] < 0]
    helps = bool(up) and not down
    wil = {}
    for m in MODELS:
        ka, kb = (sum(e["ok_at"] == 1 for e in eps[k] if e["model"] == m) for k in ("after", "page"))
        a, b = P.L.wilson(ka, n[m]), P.L.wilson(kb, n[m])
        wil[m] = "overlap" if not (a[1] < b[0] or b[1] < a[0]) else "are disjoint"
    out = {}
    out["primary"] = table(["model", "after build", "after build with the page", "difference, points [95%]", "registered reading"],
                           [(M[m], *[rows[(m, "all 34", "both", "first try")][k] for k in ("after", "page", "diff", "reading")]) for m in MODELS])
    sec = []
    for m in MODELS:
        for label, key in (("first attempts with an SQL syntax error", ("all 34", "both", "first attempts with an SQL syntax error")),
                           ("success within 4 attempts", ("all 34", "both", "within 4")),
                           ("first try, `arcadedb` only", ("all 34", "arcadedb", "first try")), ("first try, `arcadedb-jvm` only", ("all 34", "arcadedb-jvm", "first try")),
                           ("first try without R3, F4 and K4", ("31 (without R3, F4, K4)", "both", "first try")),
                           ("syntax errors without R3, F4 and K4", ("31 (without R3, F4, K4)", "both", "first attempts with an SQL syntax error"))):
            r = rows[(m, *key)]
            sec.append((M[m], label, r["after"], r["page"], r["diff"], r["reading"]))
    out["secondary"] = table(["model", "measure", "after", "with the page", "difference [95%]", "reading"], sec)
    dels = []
    for m in MODELS:
        for label, first in (("first attempts", True), ("all attempts", False)):
            vals = []
            for sc, att in ((after_sc, after_att), (page_sc, page_att)):
                rs = [r for r in sc if r["model"] == m and (r["attempt"] == 1 or not first)]
                vals.append(f"{sum(delete_form(att[(r['eid'], r['attempt'])], r) for r in rs)} of {len(rs)}")
            dels.append((M[m], label, *vals))
    out["deletes"] = table(["model", "refused delete forms in", "after", "with the page"], dels)
    verdicts = []
    for m in MODELS:
        for name, sc in (("after", after_sc), ("with the page", page_sc)):
            c = collections.Counter(r["result"] for r in sc if r["model"] == m and r["attempt"] == 1)
            verdicts.append((M[m], name, c["exception"], c["wrong_state"] + c["wrong_both"], c["wrong_answer"], c["timeout"] + c["no_code"]))
    out["verdicts"] = table(["model", "arm", "raised", "wrong store", "wrong answer only", "timeout or no code"], verdicts)
    spent = {m: sum(e["usd_batch_price"] for e in led["entries"] if e["model"] == m) for m in MODELS}
    total = sum(e["usd_batch_price"] for e in led["entries"])
    out["cost"] = table(["model", "estimate, USD", "spent, USD"], [(M[m], f"{est['per_model'][m]:.2f}", f"{spent[m]:.2f}") for m in MODELS] + [("both", f"{est['total']:.2f}", f"{total:.2f}")])
    out["helps"], out["up"], out["down"], out["wil"], out["total"], out["cap"] = helps, up, down, wil, total, est["arm_cap"]
    out["when"] = datetime.datetime.fromisoformat(when).astimezone(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    out["first_call"] = first_call.strftime("%Y-%m-%d %H:%M UTC")
    with gzip.open(os.path.join(P.FIT, "results", "manifest.json.gz"), "rt") as f:
        fit_man = json.load(f)
    after_first = min(b["created"] for k, b in fit_man["batches"].items() if k.startswith("after/") and k.split("/")[1] in ("h", "s"))
    out["hours"] = (first_call.timestamp() - after_first) / 3600
    out["rows"], out["n"], out["ver"], out["est"] = rows, n, ver, est
    return out


def render(o):
    rows, w = o["rows"], []
    a = w.append
    a(TITLE + "\n")
    a("This is a follow-up to the study on this issue. That study found that the largest error class of the ArcadeDB arms was SQL syntax errors, mostly delete statements that the parser refuses. Here I test whether one documentation page about those differences changes that. Every number below is generated by a script from the run files and the ledger; none is typed.\n")
    a("## What was fixed before the run\n")
    a(f"I committed the pre-registration of this arm (commit `{PREREG_COMMIT}` of my private notes repository, {o['when']}) before its first model call ({o['first_call']}).\n")
    a(f"- **The page.** \"ArcadeDB SQL for people who know other SQL\": rules and short examples on invented data (authors and books), written from the statement errors of the finished study. Its {o['ver']['code_blocks']} code blocks print what the page shows on both packages of the after build. A script checked that it names none of the study's tables, tasks or data.\n"
      f"- **The arms.** The after build of both packages (`arcadedb` and `arcadedb-jvm`) with one change: the page appended to the documentation in the prompt. The 34 tasks, 3 samples per task, prompts, sandbox, scoring and up to 4 attempts are those of the study. Models: `claude-haiku-5-5`, then `claude-sonnet-5-5`; no Opus. The comparison is with the study's after arm for the same models.\n"
      "- **Primary outcome.** First-try success per model, both packages together, with page minus after paired over tasks and a 95 percent bootstrap interval over tasks. The arms differ when the interval excludes 0; otherwise they are not distinguishable, which does not mean equal.\n"
      "- **Secondary.** The same per package, success within 4 attempts, first attempts with an SQL syntax error, refused delete forms, and every figure without the three tasks that the study found defective (R3, F4, K4).\n"
      "- **Decision rule.** The page counts as measured to help only if the primary interval of at least one model excludes 0 upward and neither excludes 0 downward.\n"
      f"- **Cost.** Estimate {o['est']['total']:.2f} USD, cap {o['cap']:.0f} USD, and a stop when a model would pass 1.25 times its estimate.\n")
    a("## Result\n")
    verdict = ("By the registered decision rule the page **is measured to help**: " if o["helps"] else "By the registered decision rule the page is **not** measured to help: ")
    verdict += (", ".join(f"{M[m]} first try {rows[(m, 'all 34', 'both', 'first try')]['diff']} points" for m in o["up"]) + " excludes 0 upward" if o["up"] else "no primary interval excludes 0 upward")
    verdict += ", and none excludes 0 downward." if not o["down"] else ", and at least one excludes 0 downward."
    a(verdict + "\n")
    a(o["primary"] + "\n")
    over = [M[m] for m in MODELS if o["wil"][m] == "overlap"]
    a("The Wilson 95 percent intervals of the two proportions " + ("overlap for both models" if len(over) == len(MODELS) else "overlap for " + ", ".join(over) if over else "are disjoint for both models") + ". The registered rule for this arm is the paired interval over tasks; under the study's stricter reading (disjoint Wilson intervals) an overlapping pair would count as not distinguishable.\n")
    a("## The mechanism the page aims at\n")
    a("First attempts with an SQL syntax error, both packages: " + "; ".join(f"{M[m]} {rows[(m, 'all 34', 'both', 'first attempts with an SQL syntax error')]['after']} before the page and {rows[(m, 'all 34', 'both', 'first attempts with an SQL syntax error')]['page']} with it ({rows[(m, 'all 34', 'both', 'first attempts with an SQL syntax error')]['reading']})" for m in MODELS) + ".\n")
    a(o["deletes"] + "\n")
    a("## Secondary figures\n")
    a(o["secondary"] + "\n")
    a("<details><summary>How the first attempts failed</summary>\n\n" + o["verdicts"] + "\n\n</details>\n")
    a("## Limits\n")
    a("- **In sample.** The page was written from errors of the same tasks it was tested on. It names no task and no data, but its content comes from what failed on them, so a gain here is a gain on these tasks. A held-out check, on tasks that played no part in writing the page, is the next step (plan E).\n"
      f"- The prompt with the page is longer, and the comparison arm was collected {o['hours']:.1f} hours earlier, on the same model ids.\n"
      "- One store of a few hundred records, tasks that I wrote, three of them defective as the study reported. The measure is correctness, not speed.\n"
      "- Success within 4 attempts shows no difference here: the study already found that repair closes almost every gap on these tasks.\n")
    a("## Cost\n")
    a(o["cost"] + "\n")
    a(f"Spent by the ledger of this arm: {o['total']:.2f} USD of a cap of {o['cap']:.0f} USD, at batch prices.\n")
    a("## What happens next\n")
    a("I will propose the page as a how-to page of the ArcadeDB Python documentation, and run the held-out check before I claim more than this.")
    return "\n".join(w).rstrip("\n") + "\n"


def main():
    o = build()
    text = render(o)
    if not POST.check("POST-result-page.md", text):
        raise SystemExit(1)
    assert len(text) < 65000
    open(os.path.join(HERE, "POST-result-page.md"), "w", encoding="utf-8").write(text)
    for m in MODELS:
        print(m, o["rows"][(m, "all 34", "both", "first try")]["diff"], o["rows"][(m, "all 34", "both", "first try")]["reading"], "| wilson", o["wil"][m])
    print("helps", o["helps"], "| total", round(o["total"], 4))


if __name__ == "__main__":
    main()
