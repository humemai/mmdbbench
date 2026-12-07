"""Turn the raw DdlFloor output into the markdown tables of the issue draft. Every number comes from raw/.

Usage: uv run --no-project python -I summarize.py RAWDIR [DRAFT.md]
With DRAFT.md, the text between <!-- RESULTS:BEGIN --> and <!-- RESULTS:END --> is replaced.
"""
import glob
import os
import re
import statistics
import sys
from collections import defaultdict

raw = sys.argv[1]
draft = sys.argv[2] if len(sys.argv) > 2 else None
JDKS = ["jdk25", "jdk21"]


def q(vals, p):
    s = sorted(vals)
    if not s:
        return float("nan")
    k = (len(s) - 1) * p
    lo, hi = int(k), min(int(k) + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


def med(vals):
    return statistics.median(vals) if vals else float("nan")


def f(x, nd=1):
    return "n/a" if x != x else f"{x:.{nd}f}"


def span(vals, nd=1):
    return f"{f(med(vals), nd)} ({f(q(vals, .1), nd)} to {f(q(vals, .9), nd)})"


# ---- parse the timed runs (jdk*-jvm*.out; the strace run has jvm 0 and is not a timed run)
stmt = defaultdict(list)    # (jdk, variant, idx, name, first?) -> ms
batch = defaultdict(list)   # (jdk, variant, first?) -> ms
writes = defaultdict(list)  # (jdk, variant) -> schema writes per round
evt = defaultdict(list)     # (jdk, variant, name, first?) -> ms
fsync = defaultdict(list)   # (jdk, name) -> ms
big = defaultdict(list)     # (jdk, name) -> ms
info = {}
errs = []
nruns = defaultdict(int)
for path in sorted(glob.glob(os.path.join(raw, "jdk*-jvm*.out"))):
    nruns[os.path.basename(path).split("-")[0]] += 1
    for line in open(path, encoding="utf-8"):
        p = line.rstrip("\n").split("\t")
        kind = p[0]
        if kind == "INFO":
            info[(p[1], p[3])] = p[4]
        elif kind == "ERR":
            errs.append((path, p[3], p[4]))
        elif kind == "STMT":
            jdk, variant, r, i, name, ms, w = p[1], p[3], int(p[4]), int(p[5]), p[6], float(p[7]), int(p[8])
            stmt[(jdk, variant, i, name, r == 0)].append(ms)
        elif kind == "BATCH":
            jdk, variant, r, ms, w = p[1], p[3], int(p[4]), float(p[5]), int(p[6])
            batch[(jdk, variant, r == 0)].append(ms)
            writes[(jdk, variant)].append(w)
        elif kind == "EVT":
            jdk, variant, r, name, ms = p[1], p[3], int(p[4]), p[5], float(p[6])
            evt[(jdk, variant, name, r == 0)].append(ms)
        elif kind == "FSYNC":
            fsync[(p[1], p[3])].append(float(p[5]))
        elif kind == "BIG":
            big[(p[1], p[3])].append(float(p[5]))

out = []
w = out.append
w(f"Runs analysed: {', '.join(f'{j} {nruns[j]} fresh JVMs' for j in JDKS)}. Engine "
  f"{info.get(('jdk25', 'engine'), 'n/a')}; JVMs {info.get(('jdk25', 'java'), 'n/a')} and {info.get(('jdk21', 'java'), 'n/a')}. "
  f"Cells are the median over rounds and JVMs, with the 10th to 90th percentile in parentheses. \"first\" is round 0 of "
  f"each JVM (the first database this JVM ever created), \"steady\" is rounds 1 to 9.")
if errs:
    w("")
    w("Errors seen: " + "; ".join(f"{os.path.basename(a)} {b} {c}" for a, b, c in errs))

# ---- table 1: per statement, issued one by one
w("")
w("**Table 1.** Each statement of the list issued alone with `db.command(\"sql\", ...)`, default settings, milliseconds.")
w("")
w("| # | statement | JDK 25 first | JDK 25 steady | JDK 21 first | JDK 21 steady |")
w("|---|---|---|---|---|---|")
names = {}
for (jdk, variant, i, name, first), v in stmt.items():
    names[i] = name
for i in sorted(names):
    typ = "A" if i < 5 else "B"
    cells = []
    for jdk in JDKS:
        for first in (True, False):
            cells.append(span(stmt.get((jdk, "perstmt", i, names[i], first), []), 1))
    w(f"| {i + 1} | `{names[i].replace('CREATE ', 'CREATE ', 1)}` on type {typ} | " + " | ".join(cells) + " |")
cells = []
for jdk in JDKS:
    for first in (True, False):
        cells.append(span(batch.get((jdk, "perstmt", first), []), 0))
w("| | total of the 10 | " + " | ".join(cells) + " |")

# ---- table 2: batching and the counterfactual
w("")
w("**Table 2.** The same 10 statements, total milliseconds for all 10 in a fresh database, and how many times `schema.json` was written "
  "(its own `schemaVersion` counter, read after each statement or batch).")
w("")
w("| variant | JDK 25 first | JDK 25 steady | JDK 21 first | JDK 21 steady | `schema.json` writes (JDK 25 / JDK 21) |")
w("|---|---|---|---|---|---|")
desc = {
    "perstmt": "one by one (default)",
    "script": "one `sqlscript` of 10 statements",
    "bulk": "`Schema.bulkChange` around 10 `command` calls",
    "tx": "`begin()` ... `commit()` around 10 `command` calls",
    "nofsync": "one by one, `arcadedb.fileSync` off (counterfactual)",
}
for variant in ["perstmt", "script", "bulk", "tx", "nofsync"]:
    cells = []
    for jdk in JDKS:
        for first in (True, False):
            cells.append(span(batch.get((jdk, variant, first), []), 1))
    wr = " / ".join(f(med(writes.get((jdk, variant), [])), 0) for jdk in JDKS)
    w(f"| {desc[variant]} | " + " | ".join(cells) + f" | {wr} |")

# ---- table 3: the rest of the life of the database
w("")
w("**Table 3.** Other costs in the same JVMs (the `perstmt` variant's databases), milliseconds, steady rounds.")
w("")
w("| event | JDK 25 | JDK 21 |")
w("|---|---|---|")
for name, label in [("create_db", "`DatabaseFactory.create()`"), ("first_insert", "first vertex insert (`begin`, `save`, `commit`)"),
                    ("second_insert", "second vertex insert"), ("close", "`close()` after the DDL and 2 rows"),
                    ("reopen", "`DatabaseFactory.open()` of that database")]:
    w(f"| {label} | " + " | ".join(span(evt.get((jdk, "perstmt", name, False), []), 2) for jdk in JDKS) + " |")

w("")
w("**Table 4.** What the disk does without the engine (`FSYNC` lines of the repro: 200 samples per JVM, 4 KiB files in a directory on the same file system), milliseconds.")
w("")
w("| operation | JDK 25 | JDK 21 |")
w("|---|---|---|")
for name, label in [("file_force", "`FileChannel.force(true)` of a 4 KiB file"), ("dir_force", "`force(true)` of the directory"),
                    ("schema_write_emulation_2files_1dir", "emulated schema write: 2 files written, fsync'd and renamed, then the directory fsync'd"),
                    ("schema_write_emulation_1file_1dir", "the same emulation with the `schema.prev.json` copy not fsync'd (1 file fsync, 1 directory fsync)"),
                    ("schema_write_emulation_no_fsync", "the same emulation with no fsync at all")]:
    w(f"| {label} | " + " | ".join(span(fsync.get((jdk, name), []), 2) for jdk in JDKS) + " |")

w("")
w("**Table 5.** `CREATE INDEX` on a type that already holds 100,000 vertices (one build per JVM), milliseconds.")
w("")
w("| step | JDK 25 | JDK 21 |")
w("|---|---|---|")
for name, label in [("insert_rows", "insert 100,000 vertices (10 transactions)"), ("create_index_key_unique", "`CREATE INDEX ON C (key) UNIQUE`"),
                    ("create_index_seq_notunique", "`CREATE INDEX ON C (seq) NOTUNIQUE`")]:
    w(f"| {label} | " + " | ".join(span(big.get((jdk, name), []), 0) for jdk in JDKS) + " |")

# ---- table 6: strace
MARK = re.compile(r"DDLMARK-(\w+)-(\d+)-(\w+)")
SYNC = re.compile(r"\b(fsync|fdatasync)\((\d+)<([^>]*)>\)")
REN = re.compile(r"\b(renameat2|renameat|rename)\(")
DIRNAME = re.compile(r"^(perstmt|script|bulk|tx|nofsync)_\d+$")
rows = []
for jdk in JDKS:
    path = os.path.join(raw, f"strace-{jdk}.txt")
    if not os.path.exists(path):
        continue
    cur = None
    seg = defaultdict(lambda: {"file": 0, "dir": 0, "ren": 0})
    for line in open(path, encoding="utf-8", errors="replace"):
        m = MARK.search(line)
        if m:
            cur = (m.group(1), int(m.group(2)), m.group(3))
            continue
        if cur is None or cur[2] == "end":
            continue
        s = SYNC.search(line)
        if s and "= 0" in line:
            leaf = os.path.basename(s.group(3).rstrip("/"))
            seg[cur]["dir" if DIRNAME.match(leaf) else "file"] += 1
        elif REN.search(line) and "= 0" in line:
            seg[cur]["ren"] += 1
    rows.append((jdk, seg))
if rows:
    w("")
    w("**Table 6.** System calls seen by `strace -f -y` for the statements of round 0 and 1 of one JVM per JDK, per statement (variant `perstmt`) "
      "or per batch (the other variants): file fsync / directory fsync / rename. Counts are medians over the 2 rounds.")
    w("")
    w("| unit | JDK 25 file fsync | JDK 25 dir fsync | JDK 25 renames | JDK 21 file fsync | JDK 21 dir fsync | JDK 21 renames |")
    w("|---|---|---|---|---|---|---|")
    keys = []
    for jdk, seg in rows:
        for k in seg:
            u = (k[0], k[2])
            if u not in keys:
                keys.append(u)
    order = ["perstmt", "nofsync", "script", "bulk", "tx"]
    keys.sort(key=lambda u: (order.index(u[0]) if u[0] in order else 99, int(u[1]) if u[1].isdigit() else 99))
    for u in keys:
        cells = []
        for jdk in JDKS:
            seg = dict(rows).get(jdk)
            vals = {c: [seg[k][c] for k in seg if (k[0], k[2]) == u] for c in ("file", "dir", "ren")} if seg else {}
            for c in ("file", "dir", "ren"):
                cells.append(f(med(vals.get(c, [])), 0))
        what = f"{u[0]}, statement {int(u[1]) + 1}" if (u[0] in ("perstmt", "nofsync") and u[1].isdigit()) else f"{u[0]}, whole batch of 10"
        w(f"| {what} | " + " | ".join(cells) + " |")
else:
    w("")
    w("(No strace output was found in this raw directory.)")

text = "\n".join(out) + "\n"
def region(s, name, body):
    b, e = f"<!-- {name}:BEGIN -->", f"<!-- {name}:END -->"
    assert s.count(b) == 1 and s.count(e) == 1, f"markers {name} missing or duplicated"
    head, rest = s.split(b)
    _, tail = rest.split(e)
    return head + b + "\n" + body + e + tail


if draft:
    here = os.path.dirname(os.path.abspath(__file__))
    s = open(draft, encoding="utf-8").read()
    s = region(s, "RESULTS", text)
    src = open(os.path.join(here, "DdlFloor.java"), encoding="utf-8").read()
    s = region(s, "SOURCE", "```java\n" + src + "```\n")
    envtxt = os.path.join(raw, "env.txt")
    if os.path.exists(envtxt):
        s = region(s, "ENV", "```\n" + open(envtxt, encoding="utf-8").read() + "```\n")
    with open(draft + ".new", "w", encoding="utf-8") as fh:
        fh.write(s)
    os.replace(draft + ".new", draft)
with open(os.path.join(raw, "RESULTS.md"), "w", encoding="utf-8") as fh:
    fh.write(text)
print(text)
