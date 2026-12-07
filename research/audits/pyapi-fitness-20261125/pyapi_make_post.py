"""Writes POST-PREREG.md and ISSUE-BODY.md, the public texts of the Python API fitness study, from the committed PREREG.md and the generated figures.
The cleaning is a script step so that no number is typed: PREREG.md is read as committed, its numbers are never rewritten (a wide table is cut into
narrower tables or a list, with every number kept), and the checks at the end fail on a dash, a private path, the key file name, "we" or "owner".

  uv run --no-project --python 3.12 python pyapi_make_post.py        (no network, no model call; PREREG.md itself is never touched)
"""
import json
import os
import re
import subprocess
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "pg-llm-arm-20261123"))
import pyapi_run as RUN  # noqa: E402
import pyapi_tasks as T  # noqa: E402

TITLE = "# Pre-registration: Python API fitness of the ArcadeDB Python bindings, before and after the open pull requests"
ISSUES = [474, 475, 476, 477, 478, 479, 483]


def sub1(text, old, new, count=1):
    """Replace `old` by `new`; assert that `old` occurs exactly `count` times (anchors are checked, never assumed)."""
    n = text.count(old)
    assert n == count, f"anchor {old[:60]!r} occurs {n} times, not {count}"
    return text.replace(old, new)


def resub1(text, pattern, new, count=1):
    n = len(re.findall(pattern, text))
    assert n == count, f"pattern {pattern[:60]!r} matches {n} times, not {count}"
    return re.sub(pattern, lambda m: new, text)


def parse_row(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def md_table(head, rows):
    return ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(str(x) for x in r) + " |" for r in rows]


def reshape_tables(lines):
    """Cut the wide tables: the arms table into two, the pins and documentation tables into lists, the per-cell cost table transposed."""
    out, i, seen = [], 0, set()
    while i < len(lines):
        if not lines[i].startswith("|"):
            out.append(lines[i])
            i += 1
            continue
        j = i
        while j < len(lines) and lines[j].startswith("|"):
            j += 1
        head = parse_row(lines[i])
        rows = [parse_row(x) for x in lines[i + 2:j]]
        if head[0] == "cell" and "package" in head:
            seen.add("arms")
            out += md_table(head[:4], [r[:4] for r in rows]) + [""]
            out += md_table(["cell", "documentation", "catalog text (characters)", "Python"], [[r[0], r[4], r[5], r[6]] for r in rows])
        elif head[0] == "pin":
            seen.add("pins")
            out += [f"- `{r[0]}`: `{r[1]}`, sha256 `{r[2]}`, {r[3]} bytes" for r in rows]
        elif head[0] == "document":
            seen.add("docs")
            out += [f"- `{r[0]}`: {r[1]}. Source: {r[2]}. Fetched {r[3]}. {r[4]} characters, {r[5]} times the ArcadeDB pair on `main`, sha256 `{r[6]}` (first 16 characters)." for r in rows]
        elif head[0] == "model" and head[1] == "sqlite3":
            seen.add("cells")
            cells = head[1:]
            out += md_table(["cell"] + [r[0] for r in rows], [[c] + [r[k + 1] for r in rows] for k, c in enumerate(cells)])
        else:
            out += lines[i:j]
        i = j
    assert seen == {"arms", "pins", "docs", "cells"}, seen
    return out


def clean_prereg():
    text = open(os.path.join(HERE, "PREREG.md"), encoding="utf-8").read()
    first = text.splitlines()[0]
    date = re.search(r"\((\d{4}-\d{2}-\d{2})\)$", first).group(1)
    commit = subprocess.run(["git", "-C", HERE, "log", "--diff-filter=A", "--format=%h %cs", "--", "PREREG.md"], capture_output=True, text=True, check=True).stdout.split()
    sha, cdate = commit[0], commit[1]
    text = sub1(text, first, TITLE)
    intro = (f"I wrote this pre-registration on {date} and committed it to my private notes repository (commit `{sha}`, {cdate}) before the first model call. "
             "I post it unchanged apart from the cleaning: private paths and the name of the key file are removed, mentions of me in the third person are first person, references to my private notes are reworded, "
             "and the wide tables are cut into narrower tables or lists with every number kept. The cleaning is a script step (`pyapi_make_post.py`), so no number was typed. Dated addenda at the end record decisions that I made after that commit and before the model calls they concern.")
    text = sub1(text, "Private notes, nothing posted, no model call made. Written 2026-11-25 before any model call. ", "")
    text = resub1(text, r"The study is proposed in `\.\./bindings-audit-20261124/AUDIT\.md`, section 5\.6\. Harness style and reused code: `\.\./pg-llm-arm-20261123/` \(phases 4 and 5\)\.",
                  "I proposed the study in my bindings audit of 2026-11-24 (section 5.6). The harness style and some code (a ledger with scoped caps, batches, Wilson intervals) come from phases 4 and 5 of my PostgreSQL LLM arm study.")
    text = sub1(text, "https://duckdb.org/docs/2.0/clients/python/overview, .../dbapi, https://duckdb.org/docs/2.0/sql/statements/transactions",
                "https://duckdb.org/docs/2.0/clients/python/overview, https://duckdb.org/docs/2.0/clients/python/dbapi, https://duckdb.org/docs/2.0/sql/statements/transactions")
    lines = text.split("\n")
    lines.insert(2, intro)
    lines.insert(3, "")
    text = "\n".join(lines)
    for old, new, n in [("of the owner's Anthropic credits", "of my Anthropic credits", 1), ("If the owner wants Opus regardless", "If I want Opus regardless", 1),
                        ("(the owner's rule, enforced", "(my rule, enforced", 1), ("## 7. What we will not claim", "## 7. What I will not claim", 1),
                        ("tasks written by us", "tasks written by me", 1),
                        ("The audit's own figures (AUDIT.md section 5.6:", "My earlier figures in the bindings audit (section 5.6:", 1),
                        ("../pg-llm-arm-20261123/armlib.py (imported unchanged)", "armlib.py (from my PostgreSQL arm harness, imported unchanged)", 1),
                        ("../pg-llm-arm-20261123/vendor/resultcmp.py (imported by armlib)", "resultcmp.py (imported by armlib.py)", 1)]:
        text = sub1(text, old, new, n)
    text = resub1(text, r"All commands run in `~/repos/humemai/mmdbbench/\.notes/bench/pyapi-fitness-20261125`\. ", "All commands run in the study folder. ")
    text = resub1(text, r"`ANTHROPIC_API_KEY=\$\(tr -d '\\n\\r ' < ~/\.tokens/anthropic_token\) bash pyapi\.sh run \.\.\.` \(never printed, logged or committed\)\. Run directory `~/build-scratch/pyapi-fitness/run`\.",
                  "`ANTHROPIC_API_KEY=<key> bash pyapi.sh run ...` (the key is read from a local file by that one command, and never printed, logged or committed). The run directory is `run/` next to the study folder.")
    n_cmd = text.count("ANTHROPIC_API_KEY=$(tr -d '\\n\\r ' < $API_KEY_FILE) bash pyapi.sh")
    assert n_cmd >= 6, n_cmd
    text = text.replace("ANTHROPIC_API_KEY=$(tr -d '\\n\\r ' < $API_KEY_FILE) bash pyapi.sh", "ANTHROPIC_API_KEY=<key> bash pyapi.sh")
    text = resub1(text, r"results go to `~/build-scratch/pyapi-fitness/run/` \(`attempts\.jsonl`, `scored\.jsonl`, `table-scored\.md`\) and are copied to this folder and committed in the notes repository after the run",
                  "results go to the run directory (`attempts.jsonl`, `scored.jsonl`, `table-scored.md`) and are committed unchanged in my private notes repository after the run")
    assert text.count("see the pins table") == 2
    text = text.replace("see the pins table", "see the pins below")
    lines = reshape_tables(text.split("\n"))
    return "\n".join(lines)


def issue_body():
    est = json.load(open(os.path.join(HERE, "pyapi_estimate.json")))
    seed, tasks = T.build_all()
    fam = T.task_table(tasks)
    n_mem = sum(1 for t in tasks if not t["setup"])
    n_setup = len(tasks) - n_mem
    m = RUN.MODELS
    pm = est["per_model"]
    links = ", ".join(f"ArcadeData/arcadedb-python#{n}" for n in ISSUES)
    lines = [
        "**Question.** How well does a model that has never seen a library write correct Python code for agent-memory tasks from that library's own quickstart-sized documentation, "
        "and how much of the gap to the libraries models know best do the open changes of the ArcadeDB Python bindings close? "
        "I post the pre-registration unchanged (apart from cleaning) as the first comment below; it was committed before the first model call.",
        "",
        "**Audience.** The ArcadeDB Python maintainers first, then the MMDBBench page.",
        "",
        f"**What is run.** {len(tasks)} tasks ({n_mem} memory tasks in {len(fam) - 1} families: remember, recall, correct, forget, consolidate, reason across links; {n_setup} setup tasks: open or create, define the schema, bulk load, close and reopen). "
        f"For each task a model writes one Python script from the quickstart-sized documentation of one library; the script runs in a sandbox against a seeded store, and up to 3 repairs show only the Python traceback. "
        f"Success is the final state of the store and the printed answers equal to the gold. Arms: `sqlite3`, `duckdb`, `ladybug` as baselines, and `arcadedb` and `arcadedb-jvm`, each before and after the open changes. "
        f"{RUN.SAMPLES} samples per task and arm, Wilson 95 percent intervals on every proportion. Models: `{m[0]}` and `{m[1]}`, and `{m[2]}` only through a stop rule.",
        "",
        "**What the result will decide.** Whether the changes under test change what a model gets right on the first try and after repair, and so which of them I push to land in 26.12.1 and where the quickstart needs work next. "
        "I expect no effect from #476 (typing) and #477 (import time); they are in the after build because it is the build of the pull requests.",
        "",
        f"**Changes under test.** {links}.",
        "",
        "**State.** The base wave (the three baselines and the two ArcadeDB packages before) is running. The after wave waits for a named commit that carries the changes; its wheels and documentation are recorded then and the gold check of its cells runs before its first model call.",
        "",
        f"**Cost.** At my planning scenario B the estimate is {est['haiku_sonnet_B']} USD for Haiku and Sonnet together and {pm[m[2]]['B']['total']} USD for Opus; the study cap is {RUN.PHASE_CAP:.0f} USD, and the credits expire on 2026-12-05. "
        "There is no result yet. I will post the tables here when the rounds have ended.",
    ]
    return "\n".join(lines) + "\n"


FORBIDDEN = [("em or en dash", r"[, –]"), ("private path", r"(~/|/home/|build-scratch|\.notes|\.\./)"), ("key file", r"(\.tokens|anthropic_token)"),
             ("we, us or our", r"\b(we|us|our|ours|ourselves)\b"), ("owner", r"\bowner\b"), ("AUDIT.md", r"AUDIT\.md")]


def check(name, text):
    bad = []
    for label, pat in FORBIDDEN:
        for m in re.finditer(pat, text, re.I if label in ("we, us or our", "owner") else 0):
            bad.append((label, text[max(0, m.start() - 40):m.end() + 40].replace("\n", " ")))
    print(f"{name}: {len(text.splitlines())} lines, {len(text)} characters, forbidden hits {len(bad)}")
    for b in bad:
        print("   ", b)
    return not bad


def main():
    post, body = clean_prereg() + "\n", issue_body()
    ok = check("POST-PREREG.md", post) & check("ISSUE-BODY.md", body)
    if len(body.splitlines()) > 25:
        print("ISSUE-BODY.md has more than 25 lines")
        ok = False
    if not ok:
        raise SystemExit(1)
    open(os.path.join(HERE, "POST-PREREG.md"), "w", encoding="utf-8").write(post)
    open(os.path.join(HERE, "ISSUE-BODY.md"), "w", encoding="utf-8").write(body)
    print("written")


if __name__ == "__main__":
    main()
