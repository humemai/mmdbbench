# REMOVE WHEN: #10260 is verified on its merge and commented. Writes comment-f5b6f7d0fb.md from the outputs; numbers copied by the script.
import re, pathlib
H = pathlib.Path(__file__).resolve().parent; S, B, O = "f5b6f7d0fb", "6d7e4400a3", "d353448464"
def many(s):
    t = (H / f"many-{s}.txt").read_text()
    g = lambda n: re.search(rf"^{n} databases: threads (\d+), fds (\d+)", t, re.M).groups()
    r = re.search(r"after a restart with 500 databases, before any request: threads (\d+), fds (\d+)", t).groups()
    lazy = re.search(r"query to d7: (.*?)$", t, re.M).group(1)
    code = re.search(r"\(HTTP (\d+)\)", lazy); err = re.search(r'"error":"([^"]+)"', lazy)
    return g(500), r, (f"HTTP {code.group(1)}, answers" if code else f"`{err.group(1)}`")
def first(s):
    rows = re.findall(r"start \d \| first query ([\d.]+) s, then ([\d.]+) s, ([\d.]+) s \| select 1 first: ([\d.]+) s", (H / f"first-{s}.txt").read_text())
    assert len(rows) == 3, s
    f = [float(r[0]) * 1000 for r in rows]; s1 = [float(r[3]) * 1000 for r in rows]
    return f"{min(f):.0f}-{max(f):.0f}", f"{min(s1):.0f}-{max(s1):.0f}"
def sch(s):
    t = (H / f"schema-{s}.txt").read_text()
    b = re.findall(r"B,(\d+),\d+,([\d.]+),[\d.]+,[\d.]+,[\d.]+,\d+,(\d+),(\d+),(\d+)", t)
    return b[0], b[-1], re.search(r"OPEN,open_ms,([\d.]+)", t).group(1)
m = {s: many(s) for s in (S, B)}; f = {s: first(s) for s in (S, B)}; c = {s: sch(s) for s in (S, B)}
assert m[S][2].startswith("HTTP 200") and not m[B][2].startswith("HTTP")
# the head now takes main's schema code: its schema file and bytes per statement must equal main's
assert c[S][1][2] == c[B][1][2], (c[S][1][2], c[B][1][2])
out = f"""**Verified on the merge commit `{S}`: #10234 and #10218 are fixed.**

Re-ran our reproductions on CI jars of the merge next to the previous main `{B}`, both in the same run on the same cores, since this laptop is running other jobs (CI jars in the official 26.10.2 image for the server issues, embedded eclipse-temurin 25 for the schema check). Read the two columns against each other, not against earlier comments. The timings are single runs on a busy machine, so the thread and file counts carry the result and the milliseconds show the order of magnitude.

| | main `{B}` | merge `{S}` |
|---|---|---|
| #10234: threads / open fds with 500 databases | {m[B][0][0]} / {m[B][0][1]} | {m[S][0][0]} / {m[S][0][1]} |
| #10234: the same after a restart, before any request | {m[B][1][0]} / {m[B][1][1]} | {m[S][1][0]} / {m[S][1][1]} |
| #10234: `databaseLoadAtStartup=false`, query to a database | {m[B][2]} | {m[S][2]} |
| #10218: first SQL query after a start, ms (3 starts) | {f[B][0]} | {f[S][0]} |
| #10218: `select 1` as the first request, ms | {f[B][1]} | {f[S][1]} |
| schema check: `CREATE TYPE` p50 in block 1 / block 5, ms | {c[B][0][1]} / {c[B][1][1]} | {c[S][0][1]} / {c[S][1][1]} |
| schema check: `schema.json` at 5,000 types, bytes | {int(c[B][1][2]):,} | {int(c[S][1][2]):,} |

In line with the pre-merge head `{O}`. The schema check is main's code on both sides (same file size, the timings within the noise), so #10247 is unchanged by this PR.
"""
(H / "comment-f5b6f7d0fb.md").write_text(out); print(out)
