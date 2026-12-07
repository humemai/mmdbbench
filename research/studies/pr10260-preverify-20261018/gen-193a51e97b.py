# REMOVE WHEN: #10260 is merged and verified. Copy of gen.py for the head 193a51e97b; writes comment-193a51e97b.md from the outputs (numbers copied by the script).
import re, pathlib
H = pathlib.Path(__file__).resolve().parent; S, B = "193a51e97b", "a2c54ef20f"
def many(s):
    t = (H / f"many-{s}.txt").read_text()
    g = lambda n: re.search(rf"^{n} databases: threads (\d+), fds (\d+)", t, re.M).groups()
    r = re.search(r"after a restart with 500 databases, before any request: threads (\d+), fds (\d+)", t).groups()
    lazy = re.search(r"query to d7: (.*?)$", t, re.M).group(1)
    code = re.search(r"\(HTTP (\d+)\)", lazy); err = re.search(r'"error":"([^"]+)"', lazy)
    return g(0), g(100), g(500), r, (f"HTTP {code.group(1)}, the query answers" if code else f"`{err.group(1)}`")
def first(s):
    rows = re.findall(r"start \d \| first query ([\d.]+) s, then ([\d.]+) s, ([\d.]+) s \| select 1 first: ([\d.]+) s, then the query ([\d.]+) s", (H / f"first-{s}.txt").read_text())
    f = [float(r[0]) * 1000 for r in rows]; third = [float(r[2]) * 1000 for r in rows]; s1 = [float(r[3]) * 1000 for r in rows]
    return f"{min(f):.0f}-{max(f):.0f}", f"{min(third):.1f}-{max(third):.1f}", f"{min(s1):.0f}-{max(s1):.0f}"
def sch(s):
    t = (H / f"schema-{s}.txt").read_text()
    b = re.findall(r"B,(\d+),\d+,([\d.]+),[\d.]+,[\d.]+,[\d.]+,\d+,(\d+),(\d+),(\d+)", t)
    o = re.search(r"OPEN,open_ms,([\d.]+)", t).group(1)
    return b[0], b[-1], o
m = {s: many(s) for s in (S, B)}; f = {s: first(s) for s in (S, B)}; c = {s: sch(s) for s in (S, B)}
out = f"""Pre-verified the head `{S}` with our reproductions for the three issues, against main `{B}`. Both are the CI jars put into the official 26.10.2 image (its `lib/` replaced) for the two server issues, and embedded on JDK 25 (`-XX:+UseCompactObjectHeaders`) for the schema one; 4 cores of a laptop, so read the ratios.

**#10234** (`many-dbs.sh`: create 100 then 500 databases, restart, then restart with `databaseLoadAtStartup=false` and query one):

| | main `{B}` | head `{S}` |
|---|---|---|
| threads / open fds, 0 databases | {m[B][0][0]} / {m[B][0][1]} | {m[S][0][0]} / {m[S][0][1]} |
| 100 databases | {m[B][1][0]} / {m[B][1][1]} | {m[S][1][0]} / {m[S][1][1]} |
| 500 databases | {m[B][2][0]} / {m[B][2][1]} | {m[S][2][0]} / {m[S][2][1]} |
| after a restart with 500, before any request | {m[B][3][0]} / {m[B][3][1]} | {m[S][3][0]} / {m[S][3][1]} |
| `databaseLoadAtStartup=false`, query to a database | {m[B][4]} | {m[S][4]} |

Fixed: no thread per database any more, about half the file descriptors, and a database not loaded at start opens on its first request.

**#10218** (`first-request.sh`, three server starts each):

| | main | head |
|---|---|---|
| first SQL query after a start, ms | {f[B][0]} | {f[S][0]} |
| the same query the third time, ms | {f[B][1]} | {f[S][1]} |
| `select 1` as the first request, ms | {f[B][2]} | {f[S][2]} |

Better by about a third, though the first request after a start is still many times a warm one.

**#10247** (`SchemaScale doc 5000 1000`, embedded, the same cores for both builds):

| | main | head |
|---|---|---|
| CREATE TYPE p50, block 1 / block 5, ms | {c[B][0][1]} / {c[B][1][1]} | {c[S][0][1]} / {c[S][1][1]} |
| bytes the process writes per DDL statement (`wchar`), block 1 / block 5 | {int(c[B][0][3]):,} / {int(c[B][1][3]):,} | {int(c[S][0][3]):,} / {int(c[S][1][3]):,} |
| `schema.json` at 5,000 types, bytes | {int(c[B][1][2]):,} | {int(c[S][1][2]):,} |
| open at 5,000 types, ms | {c[B][2]} | {c[S][2]} |

The cost per statement grows less and the open is much faster, but the bytes written per statement still grow with the schema exactly as on main, so the file is still rewritten whole on every DDL statement. #10259 also says it fixes #10247 and measured the same way there (its open faster, the same bytes per statement), so the two changes may overlap. Thanks.
"""
(H / "comment-193a51e97b.md").write_text(out); print(out)
