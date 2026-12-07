"""REMOVE WHEN: the 26.11.1 pre-release regression checks (README.md here) are read.

Shared by make_issue_e06.py, make_issue_e07.py, make_issue_e08.py. Reads the run outputs (out/<ID>-<set>-jdk<J>-<tag>.log, each with one `RESULT <ID> <verdict> ...` line)
and writes an issue body (or a comment) ONLY when a cell of the jar set `main` (upstream 4971f09ce2 or whatever main the run used) says REPRODUCED.
Nothing is posted: the output file is read by a person first. One paragraph per line, no em dashes (checked before writing).
"""
import argparse
import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SET_LABEL = {"main": "upstream main", "r26102": "release 26.10.2"}


def parse(out_dir, ident):
    rows = []
    for path in sorted(glob.glob(os.path.join(out_dir, f"{ident}-*-jdk*-*.log"))):
        m = re.match(rf"^{ident}-(\w+?)-jdk(\d+)-(.+)\.log$", os.path.basename(path))
        if not m:
            continue
        line = ""
        with open(path, encoding="utf-8", errors="replace") as fh:
            for raw in fh:
                if raw.startswith(f"RESULT {ident} "):
                    line = raw.rstrip("\n")
        parts = line.split(" ", 3)
        verdict = parts[2] if len(parts) > 2 else "NO-RESULT"
        eng = re.search(r"engine=(\S+) \(([0-9a-f]{40})\)", line)
        rows.append({"set": m.group(1), "jdk": m.group(2), "tag": m.group(3), "verdict": verdict, "line": line,
                     "version": eng.group(1) if eng else "?", "sha": eng.group(2) if eng else "", "log": path})
    return rows


def detail(row):
    d = row["line"].split(" jdk=", 1)[-1]
    d = d.split(" ", 1)[1] if " " in d else d
    return d.replace("|", "/")


def table(rows):
    out = ["| jar set | engine | JDK | run | verdict | evidence |", "|---|---|---|---|---|---|"]
    for r in rows:
        sha = f"`{r['sha'][:10]}`" if r["sha"] else "unknown"
        out.append(f"| {SET_LABEL.get(r['set'], r['set'])} | {r['version']} {sha} | {r['jdk']} | `{r['tag']}` | {r['verdict']} | {detail(r)} |")
    return "\n".join(out)


def build(ident, rows, title, paragraphs, java_file, run_cmd, comment=False):
    """Returns the text, or None when no `main` cell is REPRODUCED. paragraphs: list of str (one line each); {SHAS} {JDKS} are filled in."""
    hit = [r for r in rows if r["set"] == "main" and r["verdict"] == "REPRODUCED"]
    if not hit:
        return None
    shas = sorted({r["sha"][:10] for r in hit})
    jdks = sorted({r["jdk"] for r in hit})
    with open(os.path.join(HERE, java_file), encoding="utf-8") as fh:
        java = fh.read().rstrip("\n")
    body = []
    if not comment:
        body.append(f"# {title}")
        body.append("")
    for p in paragraphs:
        body.append(p.replace("{SHAS}", ", ".join(f"`{s}`" for s in shas)).replace("{JDKS}", " and ".join(jdks)))
        body.append("")
    body.append("Results, one run per cell (the release 26.10.2 column is the older engine, to tell a regression from an old bug):")
    body.append("")
    body.append(table(rows))
    body.append("")
    body.append("Reproduction (single file, `javac` then `java` against the engine jars of one build, without the shaded HA jar):")
    body.append("")
    body.append("```bash")
    body.append(run_cmd)
    body.append("```")
    body.append("")
    body.append(f"<details><summary>{java_file}</summary>")
    body.append("")
    body.append("```java")
    body.append(java)
    body.append("```")
    body.append("")
    body.append("</details>")
    text = "\n".join(body) + "\n"
    assert "\u2014" not in text, "em dash in the generated text"
    return text


def cli(ident, outfile_default):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default=os.path.join(HERE, "out"))
    ap.add_argument("--outfile", default=os.path.join(HERE, outfile_default))
    return ap.parse_args()


def finish(ident, rows, text, outfile):
    if not rows:
        print(f"{ident}: no run outputs in the out directory; nothing written", file=sys.stderr)
        return 2
    mains = [r for r in rows if r["set"] == "main"]
    print(f"{ident}: main cells: " + ", ".join(f"jdk{r['jdk']}/{r['tag']}={r['verdict']}" for r in mains))
    if text is None:
        print(f"{ident}: no REPRODUCED cell on main; nothing written (the check passed or was inconclusive)")
        return 0
    with open(outfile, "w", encoding="utf-8") as fh:
        fh.write(text)
    print(f"{ident}: wrote {outfile}")
    return 0
