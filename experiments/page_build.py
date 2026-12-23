"""Builds the MMDBBench page of one run (a `YY.MM` name) from the run's files, with no hand-typed number (humemai/mmdbbench#254).

    uv run --no-project python page_build.py            # write runs/<run>/page.json for every run
    uv run --no-project python page_build.py --check    # fail when a committed page.json is not what the run's files build

A run is a folder `runs/<YY.MM>/` with `run.json` (its name, the tables of each lane, a note per lane, the sentence on whether it compares with
earlier runs) and a payload it names (`web_benchmarks.json` for 26.12). The output, `page.json`, is the page model the site renders at
`/research/mmdbbench/<run>` (and at `/research/mmdbbench` for the latest run): sections made of text, `details` blocks, `benchmarkTable`
blocks and `notRun` blocks, plus the payload the tables read. The spec is PAGE-SPEC-v2.md.

What the build does that the old page did not:
  * the method, the machine and the settings are said once; a sentence that the payload repeats under two or more tables becomes one entry
    of "Notes shared by several tables" and is dropped from the tables;
  * a table keeps visible only its gaps (a declared absence: a cell that did not finish or cannot be expressed); its other notes sit in a
    `details` element;
  * a lane with no table of rows says "not run yet" in one line, and a table the payload names as pending does the same;
  * a solo column is never rendered for a run of the new design (the new design has no solo pass); the payload of a run decides its columns.
"""

from __future__ import annotations

import argparse
import copy
import json
import os
import re
import sys
from pathlib import Path

from page_lanes import LANES

HERE = Path(__file__).resolve().parent
# BENCH_RUNS_DIR moves the runs folder (a test builds a fixture run there); a landing never sets it.
RUNS = Path(os.environ.get("BENCH_RUNS_DIR") or HERE / "runs")
DOCS = "https://docs.humem.ai/mmdbbench/latest/"
REPO = "https://github.com/humemai/mmdbbench"
SCHEMA = 1
RUN_NAME = re.compile(r"^\d{2}\.\d{2}(\.\d+)?$")

METHOD = [
    "**Same task, same data, same machine.** Every engine in a lane answers the same queries over the same data on the same dedicated machine.",
    "**Answers are checked.** Each answer is reduced to a digest and compared between engines. A fast wrong answer is a failure, not a result.",
    "**Settings are published.** Each engine runs at its documented defaults unless the task needs a change. Every change is listed with its reason.",
    "**Equal resources.** Every engine in a lane gets the same memory cap and processor allotment, and durability is set the same way for every engine that has the setting.",
    "**Repeated runs.** Each cell is repeated and the page prints the median, never a single run. In a table, an arrow ↑ after a column name means higher is better and ↓ means lower is better; the best value of a column within one size is bold.",
    "**Limits and failures are results.** A query that cannot finish in its budget is recorded as censored, with the budget. A crash, a timeout or a refusal is recorded with the error.",
    "**Versions are exact.** Every row records the engine version and, for containers, the image digest.",
    "**History is kept.** A correction or a new run adds rows. Earlier rows stay.",
]

# who runs the benchmark; a payload that says it for itself (`who`, a run of the new design) replaces this
WHO = "MMDBBench is run by HumemAI, which also publishes an ArcadeDB Python package. ArcadeDB is one engine among the peers here, measured by the same rules: the same tasks, the same machine, published settings, and a result for every failure. The code and settings are public. A wrong result is fixed by a new row, not an edit."


def run_names() -> list[str]:
    return sorted(
        (p.name for p in RUNS.iterdir() if (p / "run.json").is_file()), key=lambda n: [int(x) for x in n.split(".")]
    )


def load_run_spec(name: str) -> dict:
    """run.json of a run alone (a landing reads it before the payload it is about to write exists)."""
    folder = RUNS / name
    run = json.loads((folder / "run.json").read_text())
    if run["run"] != name or not RUN_NAME.match(name):
        raise SystemExit(f"{folder}: run.json names run {run['run']!r}, the folder is {name!r}")
    return run


def load_run(name: str) -> tuple[dict, dict]:
    run = load_run_spec(name)
    return run, json.loads((RUNS / name / run["payload"]).read_text())


def keep_under(table: dict, *sentences: str) -> dict:
    """Add `sentences` as conditions that stay under this table, also when other tables carry the same sentence: a reader needs them beside the figures."""
    table["conditions"] = [*table["conditions"], *sentences]
    table["keep_conditions"] = [*table.get("keep_conditions", []), *sentences]
    return table


def _split_conditions(tables: list[dict]) -> tuple[dict[str, list[str]], dict[str, str]]:
    """Sentences of two or more tables: {sentence: [table ids]}; and the run-level release sentence, which the run block says instead. A sentence a table
    keeps (`keep_under`) is not counted for that table."""
    where: dict[str, list[str]] = {}
    for table in tables:
        for sentence in table["conditions"]:
            if sentence not in table.get("keep_conditions", ()):
                where.setdefault(sentence, []).append(table["id"])
    shared = {s: ids for s, ids in where.items() if len(ids) > 1}
    release = {s: "" for s in shared if s.startswith("Engine version of the ArcadeDB rows")}
    return shared, release


def build(name: str) -> dict:
    run, payload = load_run(name)
    # a run built by run_payload.py carries what 26.12 has typed in its run.json: the tables of each lane and the comparability sentence
    run = {"lane_tables": payload.get("lane_tables"), "compares": payload.get("compares"), **run}
    names = run_names()
    latest = names[-1]
    tables = {t["id"]: t for t in payload["tables"]}
    pending = payload.get("pending_tables", {})
    title_of = {t["id"]: t["title"] for t in payload["tables"]}
    shared, release = _split_conditions(payload["tables"])

    out_tables = []
    for table in payload["tables"]:
        table = copy.deepcopy(table)
        gaps = {a["why"] for a in table.get("declared_absences", [])}
        keep = set(table.pop("keep_conditions", ()))
        table["gaps"] = [s for s in table["conditions"] if s in gaps and s not in shared]
        table["conditions"] = [s for s in table["conditions"] if s not in gaps and (s not in shared or s in keep)]
        if keep:  # the model check lets these, and no other sentence, stand under two tables
            table["kept_conditions"] = [s for s in table["conditions"] if s in keep]
        out_tables.append(table)

    shared_items = []
    for sentence, ids in shared.items():
        if sentence in release:
            continue
        shared_items.append(f"{sentence} (Tables: {', '.join(title_of[i] for i in ids)}.)")

    sections: list[dict] = []
    sections.append(
        {
            "id": "about",
            "navLabel": "About",
            "eyebrow": "MMDBBench",
            "title": "The same tasks, on the same machine, for every engine.",
            "body": [
                "MMDBBench is an open benchmark of databases that hold more than one kind of data, with specialist databases as baselines. Every engine in a lane answers the same tasks over the same data on the same machine, in SQL, Cypher or its native language. Settings are published, every result names the engine version that produced it, and the raw rows are open.",
                "A lane is a shape of data and a kind of workload. Lanes are never ranked against each other, and an engine appears only in the lanes it is built for. A different workload, scale or tuning can change the order inside a lane, which is why the settings are published.",
            ],
        }
    )

    def has_rows(lane_slug: str) -> bool:
        return any(tables.get(i, {}).get("entries") for i in run["lane_tables"].get(lane_slug, []))

    overview = "\n".join(
        f"- [{ln['title']}](#{ln['slug']}): {'rows in this run' if has_rows(ln['slug']) else 'not run yet'}"
        for ln in LANES
    )
    stamp = payload["status"]["stamp"]
    st = payload["status"]
    release = st.get("release") or (
        f"ArcadeDB release of the rows: small sizes {st['small_release']}, large sizes {st['large_release']}."
    )
    if st.get("rerun_state", "landed") != "landed":
        release += (
            " The rerun of the small sizes on a newer release has not landed; its rows replace the small rows then."
        )
    run_body: list = [stamp, release, run["compares"], overview]
    run_body.append({"type": "benchmarkMachine"})
    sections.append({"id": "run", "navLabel": "Run", "eyebrow": "Run", "title": f"Run {name}.", "body": run_body})

    method_notes = [s for s in payload["conditions"] if not s.startswith("Engine version of the ArcadeDB rows")]
    method_body: list = [
        "\n".join(f"{i}. {m}" for i, m in enumerate(payload.get("method", METHOD), 1)),
        f"The full rules are in the [methodology]({DOCS}methodology/), and the settings of each engine with their reasons are on the [engines page]({DOCS}engines/).",
    ]
    if method_notes:
        method_body.append(
            {
                "type": "details",
                "summary": "Conditions that hold for every table",
                "body": ["\n".join(f"- {s}" for s in method_notes)],
            }
        )
    if shared_items:
        method_body.append(
            {
                "type": "details",
                "summary": "Notes shared by several tables",
                "body": ["\n".join(f"- {s}" for s in shared_items)],
            }
        )
    sections.append(
        {
            "id": "method",
            "navLabel": "Method",
            "eyebrow": "Method",
            "title": "How a result is produced.",
            "body": method_body,
        }
    )

    for lane in LANES:
        slug = lane["slug"]
        over = run.get("lane_overrides", {}).get(slug, {})
        body: list = [over.get("measures", lane["measures"])]
        if has_rows(slug):
            body.append(f"Data: {over.get('data', lane['data'])}. Queries: {over.get('queries', lane['queries'])}.")
        ids = run["lane_tables"].get(slug, [])
        # a run built by run_payload.py lays its lane out itself: overview, size and cost, then the collapsed tables
        if has_rows(slug) and slug in payload.get("lane_blocks", {}):
            body.extend(payload["lane_blocks"][slug])
        elif has_rows(slug):
            for tid in ids:
                if tid in pending and not tables.get(tid, {}).get("entries"):
                    body.append({"type": "notRun", "text": f"{pending[tid]} (Table: {tid}.)"})
                elif tables.get(tid, {}).get("entries"):
                    body.append({"type": "benchmarkTable", "tableId": tid})
        else:
            body.append(
                {
                    "type": "notRun",
                    "text": f"Not run yet in run {name}. Planned data: {lane['data']}. Planned queries: {lane['queries']}.",
                }
            )
        sections.append(
            {"id": slug, "navLabel": lane["title"], "eyebrow": "Lane", "title": f"{lane['title']}.", "body": body}
        )

    sections.append(
        {
            "id": "who",
            "navLabel": "Who runs it",
            "eyebrow": "Independence",
            "title": "Who runs MMDBBench, and how to correct it.",
            "body": [
                payload.get("who", WHO),
                f"If a setting for your engine differs from what you recommend, [open an issue]({REPO}/issues) with the engine and version, what we use, what you recommend and where your documentation says so. The affected cells are rerun with your configuration and published beside the earlier result. The [contribution guide]({DOCS}contribute/) covers adding an engine, a query or a lane.",
            ],
        }
    )
    sections.append(
        {
            "id": "citation",
            "navLabel": "Cite",
            "eyebrow": "Cite",
            "title": "Cite MMDBBench.",
            "body": [
                "~~~bibtex\n@misc{kim2026mmdbbench,\n      title={{MMDBBench}: an open benchmark of multi-model databases},\n      author={Taewoon Kim},\n      year={2026},\n      publisher={Zenodo},\n      doi={10.5281/zenodo.23481288},\n      url={https://github.com/humemai/mmdbbench},\n}\n~~~",
                "Cite a release of the repository rather than this page. The [Zenodo record](https://doi.org/10.5281/zenodo.23481288) lists the DOI of each release.",
            ],
        }
    )

    if name == latest:
        banner = (
            (
                "The next design of MMDBBench (lanes by the shape of the data, on pinned public datasets) is in progress; it has no run yet. "
                "This is run " + name + "."
            )
            if run.get("next_design_in_progress")
            else None
        )
    else:
        banner = f"This is run {name} as published. A newer run exists."
    keep = (
        "source",
        "generator",
        "arcadedb_version",
        "arcadedb_engines",
        "instrument",
        "setup",
        "status",
        "pending_tables",
    )
    dataset = {k: payload[k] for k in keep if k in payload}
    dataset.update(conditions=[], provenance_note="", hosts_recorded=[], tables=out_tables)
    return {
        "schema": SCHEMA,
        "run": name,
        "latest": name == latest,
        "earlier_runs": names[:-1] if name == latest else [],
        "newer_run": None if name == latest else latest,
        "banner": banner,
        "sections": sections,
        "dataset": dataset,
    }


def render(name: str) -> str:
    return json.dumps(build(name), indent=1, ensure_ascii=False, sort_keys=False) + "\n"


def latest_run() -> str:
    """The newest run folder: the run a landing publishes into unless it names another."""
    return run_names()[-1]


def table_ids_in_page_order(run: dict) -> list[str]:
    """The table ids a run's lanes name, in the order the page shows them (the lane order of page_lanes.LANES, then the order inside a lane)."""
    by_lane = run["lane_tables"]
    return [tid for lane in LANES for tid in by_lane.get(lane["slug"], [])]


def write_page(name: str) -> Path:
    """Build runs/<name>/page.json from the run's files and return its path."""
    target = RUNS / name / "page.json"
    target.write_text(render(name))
    return target


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument(
        "--check", action="store_true", help="fail when a committed page.json differs from what the run's files build"
    )
    ap.add_argument("--run", help="build only this run (default: every run)")
    args = ap.parse_args(argv)
    bad = 0
    for name in [args.run] if args.run else run_names():
        target = RUNS / name / "page.json"
        if args.check:
            if not target.is_file() or target.read_text() != render(name):
                print(
                    f"{target}: not current; run `uv run --no-project python experiments/page_build.py` and commit it",
                    file=sys.stderr,
                )
                bad += 1
        else:
            print(f"wrote {write_page(name)}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
