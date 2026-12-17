#!/usr/bin/env python3
"""Lint the page payload (experiments/results/web_benchmarks.json) for the defects a reader of the live page found by eye (humemai/mmdbbench#124, #197).

It reads only the payload: no rows, no overlay directories of the bench host, no network. `page_check.py` is the landing gate that needs those; this is
the part that runs on every pull request. Each rule is an ERROR (exit 1) or a WARNING (printed, exit 0 unless `--strict`).

ERRORS
  placeholder   a string that holds TODO, TBD, FIXME, undefined, NaN, null, None (the word in "None of" is English and passes), `{name}` or `<name>` (the source path and URL lists name a
                `<pin>` directory on purpose and are left out; the site prints it as text)
  oddity        a metric whose min, median and max are not in order; a p99 below its p50 (same unit and condition); a recall outside 0 to 1
  contradiction one backend declared absent in one table, at one size, as both `not measured` and `censored` or `failed` (#124: the ArcadeDB native
                server arm at 10M was both "not measured" and "failed inside its budget")
  label         a table whose title or dataset names a scale factor (`SF10`) that none of its size labels carries (#124: "LDBC-SNB, SF10" over a
                table whose only size was SF1); a size label that does not start with `Small:` or `Large:` as the page's Size column says; one backend
                of one table with two deployments
  pending       a table id both printed and listed as pending, or a pending table with no sentence

STRICT RULES (an error on a payload the exporter wrote; a warning on a restated payload, see below)
  run-name      a payload whose `status.run` is missing or not a run name (`26.12`: YY.MM, or YY.MM.N for a second run in one month), and a table
                entry whose own `run` differs from the payload's (humemai/mmdbbench#254: runs are named YY.MM, one address each)
  budget-form   a time budget not written `2.035 h`, `30 min`, `300 s`: `2.035 hour`, `>30m`, `>2h`. The exporter writes the new forms since #197.

A RESTATED payload (it has a `restated` field: restate_web_page.py applied the exporter's later statements to the payload of the last landing) predates
#197 and carries the old forms in its rows' marks and sentences; they are warnings there, because no row or cell is rewritten by a restate. The first full
export (the 26.12.1 landing) writes the payload without `restated` and the rule is an error from then on. `--strict` makes every warning fail.

    uv run --no-project python tools/payload_lint.py [PAYLOAD.json] [--strict] [--markdown]
"""

import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT = HERE.parent / "results" / "web_benchmarks.json"
STRICT = frozenset(
    {"budget-form", "run-name"}
)  # rule names that fail the run even without --strict, unless the payload is a restated one (LEGACY_OK)

LEGACY_OK = frozenset(
    {"budget-form", "run-name"}
)  # strict rules that stay warnings on a payload with a `restated` field: it predates the rule

RUN_NAME = re.compile(r"^\d{2}\.(0[1-9]|1[0-2])(\.\d+)?$")
PLACEHOLDER = re.compile(
    r"\b(TODO|TBD|FIXME|undefined|NaN|null)\b|\bNone\b(?!\s+of\b)|\{[A-Za-z_][A-Za-z0-9_]*\}|<[A-Za-z_][A-Za-z0-9_-]*>"
)
PATH_LISTS = ("source_paths", "source_urls", "source_path", "source_url")  # name a `<pin>` directory on purpose
BUDGET_FORMS = (
    (re.compile(r"\b\d+(?:\.\d+)? hours?\b"), "write the unit `h`: `2.035 h`"),
    (re.compile(r">\s?\d+(?:\.\d+)?m\b"), "write `min` for minutes: `>30 min` (`m` is the metre)"),
    (re.compile(r">\s?\d+(?:\.\d+)?h\b"), "write a space before the unit: `>2 h`"),
)


def strings(node, path=""):
    """Every string of the payload with its path; the key of a path-list is part of the path, so a caller can leave those out."""
    if isinstance(node, dict):
        for k, v in node.items():
            yield from strings(v, f"{path}/{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from strings(v, f"{path}[{i}]")
    elif isinstance(node, str):
        yield path, node


def _snippet(text, m):
    return text[max(0, m.start() - 40) : m.end() + 40].replace("\n", " ")


def size_tokens(text: str) -> set:
    """The sizes a sentence is about (`1M vectors`, `500k products`, `SF10`), so two declarations of one backend are compared at one size.

    Only the clause before the first semicolon counts: a later clause gives the reason ("have no result at 9.99M vectors; at 1M vectors each exceeded
    its budget" is about 9.99M, and the 1M cell is the one declared `censored`)."""
    return {
        m.group(0).lower()
        for m in re.finditer(
            r"\b\d[\d.,]*[MKk]? (?:vectors|products|documents|works|rows)\b|\bSF\d+\b", text.split(";")[0]
        )
    }


def lint(payload: dict) -> list:
    """The findings as (severity, rule, where, message); severity is `error` or `warning`."""
    out = []

    def add(sev, rule, where, msg):
        return out.append((sev, rule, where, msg))

    for path, text in strings(payload):
        in_paths = any(f"/{k}" in path for k in PATH_LISTS)
        if not in_paths:
            for m in PLACEHOLDER.finditer(text):
                add("error", "placeholder", path, f"`{m.group(0)}` in: ...{_snippet(text, m)}...")
        for pattern, fix in BUDGET_FORMS:
            for m in pattern.finditer(text):
                add("warning", "budget-form", path, f"`{m.group(0)}`: {fix}")
    status = payload.get("status")
    run = status.get("run") if isinstance(status, dict) else None
    if not (isinstance(run, str) and RUN_NAME.match(run)):
        add(
            "warning",
            "run-name",
            "status/run",
            f"the payload names no run (found {run!r}): `status.run` must be `YY.MM` or `YY.MM.N`, such as `26.12`",
        )
    tables = payload.get("tables") or []
    pending = payload.get("pending_tables") or {}
    ids = [t.get("id") for t in tables]
    for tid, sentence in pending.items():
        if tid in ids:
            add("error", "pending", f"pending_tables/{tid}", "the table is printed and also listed as pending")
        if not (isinstance(sentence, str) and sentence.strip()):
            add("error", "pending", f"pending_tables/{tid}", "a pending table with no sentence")
    for t in tables:
        tid, where = t.get("id"), f"tables/{t.get('id')}"
        sizes = [s for s in (t.get("sizes") or []) if isinstance(s, dict)]
        labels = [s.get("label") or "" for s in sizes]
        for s in sizes:
            if s.get("label") and not re.match(r"(Small|Large): ", s["label"]):
                add(
                    "error",
                    "label",
                    f"{where}/sizes",
                    f"size label `{s['label']}` does not start with `Small: ` or `Large: `",
                )
        named = set(re.findall(r"\bSF\d+\b", f"{t.get('title', '')} {t.get('dataset', '')}"))
        if labels:
            for sf in sorted(named):
                if not any(re.search(r"\b%s\b" % sf, label) for label in labels):
                    add("error", "label", where, f"the title or dataset names {sf}, but no size label does: {labels}")
        by_backend, deployments, kinds = {}, {}, {}
        for e in t.get("entries") or []:
            if isinstance(run, str) and e.get("run") not in (None, run):
                add(
                    "warning",
                    "run-name",
                    f"{where}/{e.get('backend')}",
                    f"the entry is run {e.get('run')!r}, the payload is run {run!r}",
                )
            by_backend.setdefault(e.get("backend"), []).append(e)
            deployments.setdefault(e.get("backend"), set()).add(e.get("deployment"))
            for key, m in (e.get("metrics") or {}).items():
                if not (
                    isinstance(m, dict) and all(isinstance(m.get(k), (int, float)) for k in ("min", "median", "max"))
                ):
                    continue
                at = f"{where}/{e.get('backend')}/{e.get('scale_label')}/{key}"
                if not m["min"] <= m["median"] <= m["max"]:
                    add("error", "oddity", at, f"min {m['min']}, median {m['median']}, max {m['max']} are not in order")
                if key.lower().startswith("recall") and not 0 <= m["median"] <= 1:
                    add("error", "oddity", at, f"a recall of {m['median']}")
                p = re.match(r"^(.*)p50( .*)$", key)
                twin = (e.get("metrics") or {}).get(f"{p.group(1)}p99{p.group(2)}") if p else None
                if twin and isinstance(twin.get("median"), (int, float)) and twin["median"] < m["median"]:
                    add("error", "oddity", at, f"p99 {twin['median']} is below p50 {m['median']}")
        for backend, ds in deployments.items():
            if backend and len(ds) > 1 and tid not in ("durability", "multimodel"):
                add("error", "label", f"{where}/{backend}", f"one backend with two deployments: {sorted(map(str, ds))}")
        for a in t.get("declared_absences") or []:
            kinds.setdefault(a.get("backend"), []).append((a.get("kind"), size_tokens(a.get("why") or "")))
        for backend, ks in kinds.items():
            for i, (k1, s1) in enumerate(ks):
                for k2, s2 in ks[i + 1 :]:
                    same_size = (
                        not s1 or not s2 or bool(s1 & s2)
                    )  # a sentence that names no size speaks for all of them
                    if same_size and "not measured" in (k1, k2) and {k1, k2} & {"censored", "failed"}:
                        add(
                            "error",
                            "contradiction",
                            f"{where}/{backend}",
                            f"declared absent as both `{k1}` and `{k2}` at one size",
                        )
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("payload", nargs="?", type=Path, default=DEFAULT)
    ap.add_argument("--strict", action="store_true", help="warnings fail the run too")
    ap.add_argument("--markdown", action="store_true", help="print the findings as a markdown table (the job summary)")
    args = ap.parse_args(argv)
    try:
        payload = json.loads(args.payload.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"FAIL cannot read {args.payload}: {e}")
        return 1
    if not isinstance(payload.get("tables"), list) or not payload["tables"]:
        print("FAIL the payload has no tables: a lint of nothing is not a pass")
        return 1
    found = lint(payload)
    legacy = "restated" in payload
    errors = [
        f for f in found if f[0] == "error" or (f[1] in STRICT and not (legacy and f[1] in LEGACY_OK)) or args.strict
    ]
    warns = [f for f in found if f not in errors]
    print(
        f"{args.payload}: {len(payload['tables'])} tables, {len(found)} findings ({len(errors)} failing, {len(warns)} warnings)"
        + (", a restated payload: the rules of the exporter's later forms are warnings" if legacy else "")
    )
    rules = sorted({f[1] for f in found})
    for rule in rules:
        mine = [f for f in found if f[1] == rule]
        print(f"\n{rule}: {len(mine)}" + ("" if all(f in errors for f in mine) else " (warnings)"))
        for sev, _, where, msg in mine[:8]:
            print(f"  {'FAIL' if (sev, _, where, msg) in errors else 'warn'} {where}: {msg}")
        if len(mine) > 8:
            print(f"  ... and {len(mine) - 8} more")
    if args.markdown:
        print("\n| Rule | Findings | Fails the run |\n|---|---:|---|")
        for rule in rules:
            mine = [f for f in found if f[1] == rule]
            print(f"| `{rule}` | {len(mine)} | {'yes' if any(f in errors for f in mine) else 'no (warning)'} |")
    if not errors:
        print("\nok: no failing finding")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
