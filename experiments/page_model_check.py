"""Checks the page model of every run (`runs/<run>/page.json`): headings, links and repetition (humemai/mmdbbench#254).

    uv run --no-project python page_model_check.py

Fails when: a section id or title appears twice; an in-page link `#id` has no section; a link is not https (or a site-relative path);
a paragraph of 80 characters or more appears twice on the page (the repeated text this page was rebuilt to remove); a table the lanes name has
no section; a column names a solo pass in a run that does not declare one (`"solo": true` in run.json; the new design has no solo pass);
an em dash is in the text. Reachability of the links is checked once a day on the live page by tools/check_live_page.py.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from page_build import RUNS  # noqa: E402  (the one place the runs folder is named)

LINK = re.compile(r"\]\(([^)\s]+)\)|href=\"([^\"]+)\"")


def texts(block) -> list[str]:
    if isinstance(block, str):
        return [block]
    if block.get("type") == "details":
        return [block["summary"], *[t for b in block["body"] for t in texts(b)]]
    if block.get("type") == "notRun":
        return [block["text"]]
    return []


def problems(model: dict, run: dict) -> list[str]:
    out: list[str] = []
    ids = [s["id"] for s in model["sections"]]
    titles = [s["title"] for s in model["sections"]]
    for label, items in (("section id", ids), ("section title", titles)):
        for item in sorted({i for i in items if items.count(i) > 1}):
            out.append(f"{label} {item!r} appears twice")
    paragraphs: dict[str, int] = {}
    everything: list[str] = [model.get("banner") or ""]
    for section in model["sections"]:
        for block in section["body"]:
            everything += texts(block)
    kept: dict[
        str, None
    ] = {}  # a condition kept under each table that needs it (page_build.keep_under) is one paragraph, not a repeat
    for table in model["dataset"]["tables"]:
        mine = set(table.get("kept_conditions", ()))
        kept.update(dict.fromkeys(c for c in table["conditions"] if c in mine))
        everything += table["gaps"] + [c for c in table["conditions"] if c not in mine]
    everything += kept
    for text in everything:
        for para in text.split("\n"):
            para = re.sub(r"^(\d+\.|-)\s+", "", para.strip())
            if len(para) >= 80:
                paragraphs[para] = paragraphs.get(para, 0) + 1
        for target in (a or b for a, b in LINK.findall(text)):
            if target.startswith("#"):
                if target[1:] not in ids:
                    out.append(f"link {target} has no section")
            elif not (target.startswith("https://") or target.startswith("/")):
                out.append(f"link {target} is not https or site-relative")
        if "—" in text:
            out.append(f"em dash in: {text[:60]!r}")
    out += [f"paragraph appears {n} times: {p[:70]!r}" for p, n in paragraphs.items() if n > 1]
    tables = {t["id"] for t in model["dataset"]["tables"]}
    for section in model["sections"]:
        nested = [b for d in section["body"] if isinstance(d, dict) and d.get("type") == "details" for b in d["body"]]
        for block in section["body"] + nested:
            if isinstance(block, dict) and block.get("type") == "benchmarkTable" and block["tableId"] not in tables:
                out.append(f"section {section['id']} names table {block['tableId']}, which the payload lacks")
    if not run.get("solo"):
        for table in model["dataset"]["tables"]:
            for column in table["columns"]:
                if "solo" in column.lower():
                    out.append(f"table {table['id']} has a solo column {column!r}; this run declares no solo pass")
    return out


def main() -> int:
    bad = 0
    for folder in sorted(RUNS.iterdir()) if RUNS.is_dir() else []:  # no run folder until the first results
        page = folder / "page.json"
        if not page.is_file():
            print(f"{folder.name}: no page.json", file=sys.stderr)
            bad += 1
            continue
        for p in problems(json.loads(page.read_text()), json.loads((folder / "run.json").read_text())):
            print(f"{folder.name}: {p}", file=sys.stderr)
            bad += 1
    print("page model: ok" if not bad else f"page model: {bad} problem(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
