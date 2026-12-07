"""Writes the body of the arcadedb-python docs issue and of its pull request (public text, numbers by script from errors.json and the run files, checked).
  uv run --no-project --python 3.12 python pyapi_page_github.py issue OUT
  uv run --no-project --python 3.12 python pyapi_page_github.py pr ISSUE_NUMBER OUT
"""
import collections
import json
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pyapi_page_prereg as PRE  # noqa: E402  (first: it puts the study folder on the path)
import pyapi_page_result as RES  # noqa: E402
import pyapi_make_post as POST  # noqa: E402

STUDY = "https://github.com/humemai/mmdbbench/issues/183#issuecomment-7149078518"


def facts():
    errs = json.load(open(os.path.join(HERE, "errors.json")))
    groups = collections.Counter(PRE.construct(e) for e in errs)
    addressed = sum(n for (_, where), n in groups.items() if not where.startswith("not addressed"))
    deletes = sum(n for (c, _), n in groups.items() if "DELETE" in c)
    o = RES.build()
    r = o["rows"]
    lines = []
    for m in RES.MODELS:
        first = r[(m, "all 34", "both", "first try")]
        syn = r[(m, "all 34", "both", "first attempts with an SQL syntax error")]
        lines.append((RES.M[m], first["after"].split(" = ")[0], first["page"].split(" = ")[0], first["diff"], first["reading"], syn["after"].split(" = ")[0], syn["page"].split(" = ")[0]))
    return len(errs), addressed, deletes, lines, o


def result_table(lines):
    return "\n".join(["| model | first try before | with the page | difference, points [95%] | reading | first attempts with a syntax error, before | with the page |", "|---|---|---|---|---|---|---|"]
                     + ["| " + " | ".join(x) + " |" for x in lines])


def main():
    kind = sys.argv[1]
    n_err, addressed, deletes, lines, o = facts()
    tasks = o["n"][RES.MODELS[0]]
    if kind == "issue":
        text = "\n".join([
            "Code that a language model writes from the quickstart often fails on SQL that other dialects accept and ArcadeDB refuses, and no page of these docs says so in one place.",
            "",
            f"In my study of the Python API ({STUDY}) the ArcadeDB arms raised {n_err} errors from a single statement. {deletes} of them were delete statements that the parser refuses (`DELETE EDGE ...`, `DELETE VERTEX <type> ...`), and the rest were mostly `lower()` calls, a list passed as the only parameter, and schema statements for things that exist.",
            "",
            "I would add one short how-to page, \"ArcadeDB SQL for people who know other SQL\", with runnable examples for each of these, linked from the quickstart and the nav, with a docs test that runs every block on both packages.",
            "",
            f"I tested that page in the prompt of the same study (the page was written from errors of the same tasks it was tested on, so this is an in-sample result; a held-out check is still to come). Each model ran {tasks} episodes per arm:",
            "",
            result_table(lines),
        ]) + "\n"
        out = sys.argv[2]
    else:
        issue = int(sys.argv[2])
        text = "\n".join([
            "## What does this PR do?",
            "",
            "Adds the how-to page \"ArcadeDB SQL for people who know other SQL\": create only what is missing, delete with `DELETE FROM` (vertices, links and record ids), call methods such as `toLowerCase()` on values, and pass a list as one parameter. It is linked from the nav and from the quickstart's next steps.",
            "",
            f"The page comes from the {n_err} single-statement errors that language models raised on the ArcadeDB arms of my study of this API; it addresses {addressed} of them ({deletes} are delete statements that the parser refuses).",
            "",
            f"What the study measured with the page added to the prompt, against the same build without it ({tasks} episodes per model and arm, details and rules in {STUDY}):",
            "",
            result_table(lines),
            "",
            "By the rule I fixed before the run (the paired interval over tasks excluding 0 for at least one model, and for none in the other direction) the page is measured to help. The Wilson intervals of the two proportions overlap. Success within 4 attempts showed no distinguishable change.",
            "",
            "**In-sample limit:** the page was written from errors of the same tasks it was tested on. It names no task and no data, but a held-out check on other tasks is still to come, and I would not claim a general gain before it.",
            "",
            "## Related issues",
            "",
            f"Closes #{issue}",
            "",
            "## Docs",
            "",
            "New page `docs/modules/ROOT/pages/how-to/sql-for-sql-users.adoc`, the nav entry, and one line under the quickstart's next steps. No behaviour changes, so no other page needs it.",
            "",
            "## Checklist",
            "",
            "- [x] `tests/test_docs_sql_for_sql_users_page.py` runs every block of the page and checks its output, and pins the statements the page calls refused (passes on `arcadedb-jvm` and on `arcadedb`, wheels of `main`)",
            "- [x] The Antora build of the component passes locally with warnings as failures",
            "- [x] `uvx pre-commit run --files <changed files>` passes",
        ]) + "\n"
        out = sys.argv[3]
    if not POST.check(os.path.basename(out), text):
        raise SystemExit(1)
    open(out, "w", encoding="utf-8").write(text)
    print(out, len(text))


if __name__ == "__main__":
    main()
