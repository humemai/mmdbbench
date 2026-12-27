"""What each part of the benchmark tests, and what it does not (humemai/mmdbbench#900): `coverage.tsv` is the list, `../docs/coverage.md` the page made from it.

A row is a kind of work, the parts of the benchmark it speaks of, a state, and `where`:
  yes    the file that does it (relative to `experiments/`), which has to exist
  part   an open issue (`#N`) or `page`; the note says what is there
  no     an open issue (`#N`) or `page`: the page lists it under "Not tested"
  na     nothing; the note says why the work does not apply

    python coverage_check.py [--write] [--offline]     --write makes the page; --offline skips the state of the issues (needs `gh`)

Exit 1 when a kind misses a part or names it twice, a file is gone, an issue is closed, the page is not up to date, or a lane of the kit has no part in the list.
"""

import csv
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PAGE = HERE.parent / "docs" / "coverage.md"
KIT = HERE.parent / "research" / "studies" / "small-pass-20261227" / "config.env"
PARTS = {  # part of the benchmark -> the lane name of the kit
    "table OLTP": "table",
    "table OLAP": "table",
    "document OLTP": "document",
    "document OLAP": "document",
    "graph OLTP": "graph",
    "graph OLAP": "graph",
    "vector": "vector",
    "text search": "text",
    "time series": "ts",
    "key-value": "kv",
    "cross-model": "cross_model",
    "lifecycle": "lifecycle",
}
STATES = {"yes": "yes", "part": "partly", "no": "no", "na": "-"}
ISSUE = re.compile(r"#(\d+)")
TEXT_TYPES = re.compile(
    r"\bT(\d\d)(?: to T(\d\d))?\b"
)  # the text query and write types that a note names, `T06` or `T01 to T08`


def read(file=HERE / "coverage.tsv"):
    with open(file, encoding="utf-8", newline="") as f:
        return [dict(r, models=r["models"].split(", ")) for r in csv.DictReader(f, delimiter="\t", restval="")]


def scheduled_types(kit_text):
    """The text types that the kit's `TX_DATASETS` and `TX_CONFIGS` give a cell (humemai/mmdbbench#916), by the lane's own `cell_list`."""
    sys.path.insert(0, str(HERE / "text_search_lane"))
    import text_search_cells as tc

    def value(name):
        return re.search(rf"^{name}=(\S+)", kit_text, re.M)[1].split(",")

    return {
        tc.split_workload(c["workload"])[0]
        for key in value("TX_DATASETS")
        for c in tc.cell_list(value("TX_BACKENDS"), tc.data.DATASETS[key]["scale"], configs=value("TX_CONFIGS"))
    }


def unscheduled(rows, kit_text):
    """A text type that the list calls tested and that no cell of the kit runs."""
    run = scheduled_types(kit_text)
    out = []
    for r in rows:
        if r["state"] != "yes" or "text search" not in r["models"]:
            continue
        for a, b in TEXT_TYPES.findall(r["note"]):
            missing = [t for t in (f"T{i:02d}" for i in range(int(a), int(b or a) + 1)) if t not in run]
            if missing:
                out.append(f"{r['kind']}: the list names {', '.join(missing)}, and the kit schedules no cell of it")
    return out


def problems(rows, kit_text, issue_open=None):
    """The list of what is wrong; `issue_open(n)` says whether an issue is open, None skips that check."""
    out, seen, issues = [] if rows else ["the list has no rows"], {}, set()
    for r in rows:
        at = f"{r['kind']} ({', '.join(r['models'])})"
        for m in r["models"]:
            if m not in PARTS:
                out.append(f"{at}: no part is named '{m}'")
            seen.setdefault(r["kind"], []).append(m)
        state, where = r["state"], r["where"]
        if state not in STATES:
            out.append(f"{at}: the state '{state}' is not one of {', '.join(STATES)}")
        elif state == "yes" and not (where and (HERE / where).is_file()):
            out.append(f"{at}: the file '{where}' does not exist")
        elif state in ("no", "part"):
            if ISSUE.fullmatch(where):
                issues.add(int(where[1:]))
            elif where != "page":
                out.append(f"{at}: '{where}' is neither an issue nor `page`")
        elif state == "na" and (where or not r["note"]):
            out.append(f"{at}: work that does not apply has a note with the reason, and no file or issue")
    for kind, names in seen.items():
        missing, twice = [m for m in PARTS if m not in names], sorted({m for m in names if names.count(m) > 1})
        if missing:
            out.append(f"{kind}: nothing is said about {', '.join(missing)}")
        if twice:
            out.append(f"{kind}: said twice for {', '.join(twice)}")
    kit = re.search(r'^LANES="([^"]*)"', kit_text, re.M)
    # graph_lsqb, graph_snb and graph_snb_bi are the graph lane on the data of a suite (#993), not parts of their own
    lanes = {"graph" if x.startswith("graph_") else x for x in kit.group(1).split()} if kit else set()
    if lanes != set(PARTS.values()):
        out.append(f"the lanes of the kit and of this list differ: {', '.join(sorted(lanes ^ set(PARTS.values())))}")
    out += unscheduled(rows, kit_text)
    if issue_open:
        out += [
            f"#{n} is closed, and the list still calls its work missing" for n in sorted(issues) if not issue_open(n)
        ]
    return out


def page(rows):
    cell = {(r["kind"], m): STATES[r["state"]] for r in rows for m in r["models"]}
    kinds = list(dict.fromkeys(r["kind"] for r in rows))
    out = [
        "# What is tested, and what is not",
        "",
        "Each column describes a part of the benchmark. A yes means the harness implements the workload. A dash means it does not apply. The [coverage list](https://github.com/humemai/mmdbbench/blob/main/experiments/coverage.tsv) names the source file behind each yes.",
        "",
        "**Run 26.12.1 uses one client per test in every column.** The harness also supports concurrent clients for some workloads. They are excluded from this run. [#1065](https://github.com/humemai/mmdbbench/issues/1065) tracks a separate comparison across data models.",
        "",
        "| | " + " | ".join(PARTS) + " |",
        "|---|" + "---|" * len(PARTS),
    ]
    out += [f"| {k} | " + " | ".join(cell[k, m] for m in PARTS) + " |" for k in kinds]
    out += ["", "## Not tested, or only in part", "", "| Work | Where it is missing | Plan |", "|---|---|---|"]
    for r in rows:
        if r["state"] in ("no", "part"):
            models = "everywhere" if len(r["models"]) == len(PARTS) else ", ".join(r["models"])
            n = ISSUE.fullmatch(r["where"])
            plan = f"[#{n[1]}](https://github.com/humemai/mmdbbench/issues/{n[1]})" if n else "none"
            out.append(f"| {r['kind']}{': ' + r['note'] if r['note'] else ''} | {models} | {plan} |")
    out += ["", "## Does not apply", "", "| Work | Where | Why |", "|---|---|---|"]
    out += [f"| {r['kind']} | {', '.join(r['models'])} | {r['note']} |" for r in rows if r["state"] == "na"]
    return "\n".join(out) + "\n"


def gh_open(n):
    cmd = ["gh", "api", f"repos/humemai/mmdbbench/issues/{n}", "--jq", ".state"]
    return subprocess.run(cmd, check=True, capture_output=True, text=True).stdout.strip() == "open"


def main(argv):
    rows = read()
    bad = problems(rows, KIT.read_text(encoding="utf-8"), None if "--offline" in argv else gh_open)
    if not bad:
        if "--write" in argv:
            PAGE.write_text(page(rows), encoding="utf-8")
        elif not PAGE.is_file() or PAGE.read_text(encoding="utf-8") != page(rows):
            bad.append("docs/coverage.md is not what coverage.tsv gives: run `python coverage_check.py --write`")
    for b in bad:
        print(b)
    print(f"{len(rows)} rows, {len(bad)} problems")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
