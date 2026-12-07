#!/usr/bin/env python3
"""REMOVE WHEN: the #10306 pre-verification comment is posted (2026-10-19). Writes comment-10306.md from out-<sha>-<jdk>.txt."""
import re, filecmp
from pathlib import Path
H = Path(__file__).parent; P, M = "0e344053a2", "a830b2114a"
for s in (P, M): assert filecmp.cmp(H / f"out-{s}-25.txt", H / f"out-{s}-21.txt", shallow=False)
def res(s):
    d = {}
    for l in (H / f"out-{s}-25.txt").read_text().splitlines():
        m = re.match(r"RESULT (.+?)(?: \| .*?)? -> ?(.*)$", l)
        if m: d[m.group(1)] = m.group(2)
    return d
p, m = res(P), res(M)
plain = p["plain query"]; assert plain == m["plain query"]
def cell(v):
    if v.startswith("EXC"): return "`" + v.split(" <- ")[0].replace("EXC ", "") + "`"
    if v == "ok": return "ok"
    if v == "": return "no rows"
    return "same rows as the plain query" if v == plain else "`" + v[:80] + "`"
rows = [("CREATE MATERIALIZED VIEW (default refresh)", "create default refresh"), ("  read back", "default-refresh view"),
        ("CREATE MATERIALIZED VIEW ... REFRESH INCREMENTAL", "create REFRESH INCREMENTAL"), ("  read back", "incremental view"),
        ("INSERT INTO T FROM the query, in a transaction", "INSERT INTO T FROM the same query, in a transaction"), ("  read back", "T after the INSERT"),
        ("after close and reopen: vm", "after reopen, vm"), ("after close and reopen: vi", "after reopen, vi"), ("after close and reopen: T", "after reopen, T")]
o = [f"Pre-verified the head `{P}` against main `{M}` with `MvSubquery.java` from #10264 (CI-built jars, embedded, eclipse-temurin 25 with `-XX:+UseCompactObjectHeaders` and 21, which print the same): **fixed, and fine to merge from my side.**", ""]
o.append(f"The query is `SELECT id, (SELECT count(*) FROM Owner) AS oc FROM Base WHERE n < 3`, whose plain answer is `{plain[:120]}`.")
o.append("")
o.append(f"| step | main `{M}` | head `{P}` |"); o.append("|---|---|---|")
for label, k in rows:
    o.append(f"| {label.strip() if not label.startswith('  ') else '&nbsp;&nbsp;' + label.strip()} | {cell(m.get(k, '(type absent)')) if k in m else '(type absent)'} | {cell(p[k])} |")
o.append("")
o.append("The control (a materialized view without the subquery, `REFRESH INCREMENTAL`) is ok on both builds. The reopen rows read the stored values from disk in a new session, so the list of maps round-trips through the serializer, not only through the session that wrote it.")
(H / "comment-10306.md").write_text("\n".join(o) + "\n"); print("\n".join(o))
