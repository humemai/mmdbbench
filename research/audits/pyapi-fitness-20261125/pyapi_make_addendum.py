"""Writes the dated addendum for the AFTER build: appended to PREREG.md (private, between markers, replaced on every run), POST-addendum-after.md (public
text, cleaned like POST-PREREG.md) and a regenerated POST-PREREG.md. Every number comes from a file or from git: the CI record (pyapi_after_ci.json), the wheel
record, the documentation manifest, the gold results, the registered estimate and a re-estimate with the real prompt sizes. State-dependent parts say what is
not recorded yet; while any is missing the public file starts with a DRAFT line and must not be posted.

  uv run --no-project --python 3.12 python pyapi_make_addendum.py      (no network, no model call, no key)
"""
import datetime
import json
import os
import subprocess
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "pg-llm-arm-20261123"))
import pyapi_arms as A  # noqa: E402
import pyapi_make_post as POST  # noqa: E402
import pyapi_run as RUN  # noqa: E402

CLONE = os.path.expanduser("~/repos/humemai/arcadedb-python")
BEGIN, END = "<!-- ADDENDUM-AFTER BEGIN -->", "<!-- ADDENDUM-AFTER END -->"
# the five merged pull requests, as named by the maintainer of the run on 2026-11-25 (each is checked against git below); the registered list named the issues
PRS = [(483, "426b1caae3", "error codes, hints and subclasses", "#475"), (480, "cb7d4dab8e", "open_or_create_database", "#474"), (481, "4e41bb9b2b", "typing (py.typed and hints)", "#476"),
       (482, "2d06e46385", "lazy imports", "#477"), (479, "edf6786bbd", "auto-transaction default", "#478")]
API_LIMIT_LIFTS = "2026-12-01 00:00 UTC"  # from the API error text of the Haiku chain, 2026-11-25
BARE_NEGATIVE = "gold_negative_bare_before.json"


def jl(name, default=None):
    p = os.path.join(HERE, name)
    return json.load(open(p)) if os.path.exists(p) else default


def git(*args):
    return subprocess.run(["git", "-C", CLONE, *args], capture_output=True, text=True, check=True).stdout.strip()


def build():
    ci = jl("pyapi_after_ci.json", {})
    head = ci.get("head") or git("rev-parse", "origin/main")
    wheels = jl("pyapi_wheels.json", {}).get("after")
    docs = jl("docs/MANIFEST.json")["docs"]
    da, db = docs["arcadedb-after"], docs["arcadedb-before"]
    gold = jl("gold_results_after.json")
    var = jl("gold_results_after_variants.json")
    neg = jl(BARE_NEGATIVE, {})
    est = jl("pyapi_estimate.json")
    today = datetime.date.today().isoformat()
    missing = []
    L = []
    w = L.append
    w(f"## 14. Addendum 1 ({today}): the after build, named before any call of the after wave\n")
    w("I name the after build and record what I decided while preparing it. The text of sections 1 to 13 is not changed; this addendum is dated and goes with the pre-registration.\n")
    w("### The build\n")
    for n, sha, what, issue in PRS:
        git("merge-base", "--is-ancestor", sha, head)  # raises when a pull request is not in the head
    w(f"The after build is `main` of ArcadeData/arcadedb-python at commit `{head}` ({git('log', '-1', '--format=%s', head)}). It is the newest commit of `main` and it holds all five merged pull requests (each checked with `git merge-base --is-ancestor`): "
      + "; ".join(f"#{n} (`{sha[:7]}`, {what}, for {issue})" for n, sha, what, issue in PRS) + ". The registered list named the issues #474 to #477 and #479; the pull requests that closed them carry other numbers.\n")
    if ci and ci.get("jvm", {}).get("conclusion") == "success" and ci.get("native", {}).get("conclusion") == "success" and wheels:
        w(f"CI of that head, both completed with success: Test JVM run {ci['jvm']['run']} and Test native run {ci['native']['run']}. The wheels (linux x86-64, downloaded read-only from the artifacts of those runs, not built here):\n")
        w("\n".join(f"- `{wheels[k]['file']}`: sha256 `{wheels[k]['sha256']}`, {wheels[k]['bytes']} bytes, source commit `{wheels[k]['source_commit']}`" for k in ("jvm", "native")) + "\n")
    else:
        missing.append("wheels")
        w(f"CI of that head had not finished when I wrote this: Test JVM {ci.get('jvm', {}).get('status', 'unknown')} (run {ci.get('jvm', {}).get('run', 'unknown')}) and Test native {ci.get('native', {}).get('status', 'unknown')} "
          f"(run {ci.get('native', {}).get('run', 'unknown')}), checked {ci.get('checked_utc', 'unknown')}. **The wheel hashes are not recorded yet.** I will add them by rerunning `pyapi_after.sh` once both runs have completed with success.\n")
    w("### Documentation\n")
    w(f"The after cells get the quickstart and transactions pages at that commit: `{da['chars']}` characters, sha256 `{da['sha256']}` (the before pair: {db['chars']} characters). "
      f"The pages are {da['chars'] / db['chars']:.2f} times the size of the before pair because they describe the new behaviour. I checked the text by script: ")
    txt = open(os.path.join(HERE, da["file"]), encoding="utf-8").read()
    checks = [("each write outside a transaction commits by itself", "Each write commits by itself." in txt), ("`open_or_create_database` is named", txt.count("open_or_create_database") >= 1),
              ("`TransactionError` with `e.code` and `e.hint` is shown", "e.code" in txt and "e.hint" in txt and "TransactionError" in txt), ("strict mode is `set_auto_transaction(False)`", "set_auto_transaction(False)" in txt),
              ("the old rule \"Writes need a transaction.\" is gone", "Writes need a transaction." not in txt)]
    w("; ".join(f"{c}: {'yes' if ok else 'NO'}" for c, ok in checks) + ". No page still says that a bare write raises by default; the strict mode is described as strict mode, and `commit()` with nothing open still raises, as it does in the build.\n")
    w("The registered size rule compares each baseline's pages with the before pair (within 0.8 to 1.25): " + ", ".join(f"{k} {docs[k]['chars'] / db['chars']:.2f}" for k in ("sqlite3", "duckdb", "ladybug"))
      + ", which still holds. Against the after pair the same ratios are " + ", ".join(f"{k} {docs[k]['chars'] / da['chars']:.2f}" for k in ("sqlite3", "duckdb", "ladybug"))
      + ", so sqlite3 and LadybugDB fall below 0.8. **Decision:** I keep the pages as shipped and do not trim them, because the question is what the build is worth with the documentation it ships. "
      "The before-against-after contrast therefore also carries a documentation difference (more text, and text about the new behaviour); I will say so when I report it, and I will not read an after-against-baseline difference as an effect of the API alone.\n")
    w("### Reference solutions\n")
    if gold:
        by = {c: sum(1 for k, v in gold.items() if k.split("|")[0] == c and v["result"] == "correct") for c in A.AFTER_CELLS}
        n = {c: sum(1 for k in gold if k.split("|")[0] == c) for c in A.AFTER_CELLS}
        w("The gold check on the after cells (the same reference solutions as for the before cells, run through the same sandbox and scorer): " + ", ".join(f"{c} {by[c]} of {n[c]}" for c in A.AFTER_CELLS) + ".")
    else:
        missing.append("gold")
        w("The gold check on the after cells has not run yet (it needs the wheels).")
    w("The reference solutions of the after cells are the standard ones: `S1` tests for the directory and calls `create_database` or `open_database`, and every write is inside `with db.transaction():`, which keeps working on the after build. "
      "The model sees only the documentation, so two variants test that the new behaviour is real: `new_api` (`S1` through `open_or_create_database`) and `bare` (every write task with its transaction block removed, relying on the new default).")
    if var:
        cnt = {}
        for k, v in var.items():
            c, vr, _ = k.split("|")
            cnt.setdefault((c, vr), {}).setdefault(v["result"], 0)
            cnt[(c, vr)][v["result"]] += 1
        w(" Result: " + "; ".join(f"{c} {vr} {sum(d.values())} scripts {d}" for (c, vr), d in sorted(cnt.items())) + ".")
    else:
        missing.append("variants")
    if neg:
        d = {}
        for v in neg.values():
            d[v["result"]] = d.get(v["result"], 0) + 1
        w(f" The same `bare` variant on the before build, as a negative control: {sum(d.values())} scripts, {d} (the read-only tasks pass, every write raises \"Transaction not begun\").")
    w("")
    w("### What I decided\n")
    w("- The after wave uses the same prompts, rules, scoring, samples (3 per task and arm), rounds and stop rules as the base wave; only the library build and its pages differ.")
    w("- The harness chain did not resume after a stop: a finished round 1 ended the loop, so round 2 would never have run. I changed `cmd_chain` in `pyapi_run.py` to score a collected round, skip finished rounds and go on to the next, and rehearsed it on a copy of the real run directory against the stub model over the mock transport (`pyapi_resume_test.py`; the scripted model, no network). The scoring, the prompts and the requests are unchanged.")
    w(f"- The Haiku base wave has finished round 1 (collected and scored) and its repair rounds are still to run. Nothing of the base wave has been changed. The cap of this study stays {RUN.PHASE_CAP:.0f} USD.")
    w("")
    w("### Re-estimate of the after wave with the real prompt sizes\n")
    sizes = RUN.cell_sizes(A.AFTER_CELLS)
    rows = []
    for m in RUN.MODELS:
        row = [m]
        for sc, sp in RUN.SCEN.items():
            now = round(RUN.SAMPLES * sum(RUN.scenario_cost(m, sizes[c], sp) for c in A.AFTER_CELLS), 3)
            row.append(f"{now} (registered {est['per_model'][m][sc]['after_wave']})")
        rows.append(row)
    w("Mean prompt per attempt now: " + ", ".join(f"{c} {round(sum(x[0] for x in sizes[c]) / len(sizes[c]) / RUN.CHARS_PER_TOKEN)} tokens" for c in A.AFTER_CELLS) + f" (registered: {est['prompt_tokens']['arcadedb-after']}, which used the before pages). Estimated cost of the after wave in USD, batch prices, scenarios as registered:\n")
    w("\n".join(POST.md_table(["model", "scenario A", "scenario B", "scenario C"], rows)) + "\n")
    w("### Order of the runs once the limit lifts\n")
    w("Each command is run alone, the key in the environment of that one command; the chain resumes where it stopped. Run them one after the other, because two chains writing the same files at once are not safe.\n")
    K = "ANTHROPIC_API_KEY=<key> "
    w("```\n" + "\n".join([
        "bash pyapi_after.sh                                   # no key; prepares the after build once the CI runs of the head are green",
        K + "bash pyapi.sh run chain --model claude-haiku-5-5 --wave base      # resumes with round 2",
        K + "bash pyapi.sh run chain --model claude-sonnet-5-5 --wave base",
        "bash pyapi.sh run init --wave after --models claude-haiku-5-5,claude-sonnet-5-5 --samples 3   # after this addendum is posted",
        K + "bash pyapi.sh run chain --model claude-haiku-5-5 --wave after",
        K + "bash pyapi.sh run chain --model claude-sonnet-5-5 --wave after",
        "bash pyapi.sh run table",
        "bash pyapi.sh run opus-check --wave base",
        "bash pyapi.sh run init --wave base --models claude-opus-5-5 --samples 3     # only on ALLOW",
        K + "bash pyapi.sh run chain --model claude-opus-5-5 --wave base",
        "bash pyapi.sh run opus-check --wave after",
        "bash pyapi.sh run init --wave after --models claude-opus-5-5 --samples 3    # only on ALLOW",
        K + "bash pyapi.sh run chain --model claude-opus-5-5 --wave after"]) + "\n```\n")
    return "\n".join(L), missing, today


def main():
    body, missing, today = build()
    path = os.path.join(HERE, "PREREG.md")
    text = open(path, encoding="utf-8").read()
    block = f"{BEGIN}\n{body}\n{END}\n"
    if BEGIN in text:
        a, b = text.index(BEGIN), text.index(END) + len(END) + 1
        text = text[:a] + block + text[b:]
    else:
        text = text.rstrip("\n") + "\n\n" + block
    open(path, "w", encoding="utf-8").write(text)
    pub = ["# Addendum: the after build of the Python API fitness study", ""]
    if missing:
        pub = ["DRAFT, do not post: not recorded yet: " + ", ".join(missing) + ".", ""] + pub
    pub += [f"I wrote this addendum on {today}, before the first model call of the after wave, and I post it unchanged apart from the cleaning. It belongs to the pre-registration I posted earlier.", "", body.split("\n", 1)[1].lstrip("\n")]
    pub_text = "\n".join(pub).rstrip("\n") + "\n"
    pub_text = pub_text.replace("## 14. Addendum 1", "## Addendum 1")
    ok = POST.check("POST-addendum-after.md", pub_text)
    if not ok:
        raise SystemExit(1)
    open(os.path.join(HERE, "POST-addendum-after.md"), "w", encoding="utf-8").write(pub_text)
    POST.main()
    print("addendum written; missing:", missing or "nothing")


if __name__ == "__main__":
    main()
