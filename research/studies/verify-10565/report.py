#!/usr/bin/env python3
# REMOVE WHEN: see run_all.sh. report.py BASE10 HEAD10 -> results.md (tables from logs/).
import re, sys, os, subprocess
H = os.path.dirname(os.path.abspath(__file__)); L = H + "/logs"; B, T = sys.argv[1], sys.argv[2]
out = []; P = out.append
def rows(S):
    d = {}
    for l in open("%s/TsIssue-%s.txt" % (L, S), errors="replace"):
        if l.startswith("ROW|"):
            k, kind, w, p, ts, doc, e, tok, dok = l.rstrip("\n").split("|")
            d[(kind, w, p)] = (ts, doc, e, tok, dok)
    return d
b, t = rows(B), rows(T)
ISSUE = [("SELECT", "ts >= 2000.5", "-"), ("SELECT", "ts = 2000.5", "-"), ("SELECT", "ts < 2000.5", "-"), ("DELETE leaves", "ts >= 2000.5", "-"), ("DELETE leaves", "ts = 2000.5", "-"), ("DELETE leaves", "ts < 2000.5", "-"),
         ("SELECT", "ts <= 2000.5", "-"), ("SELECT", "ts > 2000.5", "-"),
         ("SELECT", "ts <= 1e19", "-"), ("SELECT", "ts < 1e19", "-"), ("SELECT", "ts > -1e19", "-"), ("DELETE leaves", "ts <= 1e19", "-")]
for p in ["1.7976931348623157E308(Double)", "Infinity(Float)", "NaN(Double)", "9223372036854775808(BigDecimal)", "9223372036854775808(BigInteger)"]: ISSUE.append(("SELECT", "ts <= :p", p))
ISSUE += [("SELECT", "1000 <> ts", "-"), ("SELECT", "ts <> 1000", "-")]
def verdict(x, y):
    if x is None or y is None: return "MISSING"
    wb, wh = x[3], y[3]
    if wh == "-": return "NaN: PR TS == twin" if y[0] == y[1] else "NaN: PR TS differs from twin"
    if wb == "false" and wh == "true": return "FIXED"
    if wb == "true" and wh == "true": return "right on both"
    if wb == "true" and wh == "false": return "REGRESSED"
    return "NOT FIXED"
P("## #10560 issue-body cases (TIMESERIES type D1; twin = plain document type D2, same rows 1000, 2000, 3000; expected = exact decimal oracle)\n")
P("| kind | WHERE | param | base TS | PR TS | expected | PR twin | fixed |"); P("|---|---|---|---|---|---|---|---|")
for k in ISSUE:
    x, y = b.get(k), t.get(k)
    if y is None: continue
    P("| %s | `%s` | %s | %s | %s | %s | %s | %s |" % (k[0], k[1], k[2], x[0] if x else "?", y[0], y[2], y[1], verdict(x, y)))
from collections import Counter
c = Counter(verdict(b.get(k), t.get(k)) for k in t if k not in ISSUE)
P("\n## All other shapes in TsIssue (every operator, both sides, literals and parameter classes, BETWEEN/NOT/OR/AND residuals; SELECT and DELETE)\n")
P("Counts over %d shapes: %s\n" % (sum(c.values()), ", ".join("%s %d" % kv for kv in sorted(c.items()))))
bad = [(k, b.get(k), t[k]) for k in t if k not in ISSUE and verdict(b.get(k), t[k]) in ("NOT FIXED", "REGRESSED", "NaN: PR TS differs from twin", "MISSING")]
P("| kind | WHERE | param | base TS | PR TS | expected | PR twin | verdict |"); P("|---|---|---|---|---|---|---|---|")
for k, x, y in bad: P("| %s | `%s` | %s | %s | %s | %s | %s | %s |" % (k[0], k[1], k[2], x[0] if x else "?", y[0], y[2], y[1], verdict(x, y)))
if not bad: P("| (none) | | | | | | | |")
P("\nTwin (plain document type) wrong against the oracle: base %d, PR %d." % (sum(1 for v in b.values() if v[4] == "false"), sum(1 for v in t.values() if v[4] == "false")))
# DATETIME property
def dt(S):
    return {l.split("|")[1]: l.rstrip("\n").split("|")[2] for l in open("%s/TsIssue-%s.txt" % (L, S), errors="replace") if l.startswith("DT|")}
DE = {"2000 = dt": "[00:02]", "dt = 2000": "[00:02]", "1000 <> dt": "[00:02, 00:03]", "dt <> 1000": "[00:02, 00:03]", "dt >= 2000.5": "[00:03]", "dt = 2000.5": "[]", "dt < 2000.5": "[00:01, 00:02]", "dt <= 2000": "[00:01, 00:02]", "2000 < dt": "[00:03]", "dt BETWEEN 1500 AND 2500": "[00:02]"}
db_, dh = dt(B), dt(T)
P("\n## Plain DATETIME property (PR claims `2000 = dt` was wrong too; rows dt = 1970-01-01T00:00:01, :02, :03; shown as seconds)\n")
P("| WHERE | base | PR | expected | fixed |"); P("|---|---|---|---|---|")
for w, e in DE.items(): P("| `%s` | %s | %s | %s | %s |" % (w, db_.get(w), dh.get(w), e, "yes" if dh.get(w) == e and db_.get(w) != e else ("right on both" if dh.get(w) == e else "NO")))
# TsBound differential
def blocks(S):
    d = {}; cur = None
    for l in open("%s/TsBound-%s.txt" % (L, S), errors="replace"):
        m = re.match(r"(SELECT-DIFF|DELETE-DIFF|DELETE-REFUSED-BUT-CHANGED) where=\[(.*)\] p=(.*)$", l.rstrip("\n"))
        if m: cur = (m.group(1), m.group(2), m.group(3)); d[cur] = []
        elif cur and l.startswith("   "): d[cur].append(l.strip())
        elif l.startswith(("SELECT compared", "DELETE compared")): d[("SUMMARY", l.split(" compared")[0], "")] = [l.strip()]
    return d
tb, th = blocks(B), blocks(T)
P("\n## TsBound differential (hunt harness: 450 SELECT and 422 DELETE shapes at and around the Long limits, TS vs plain-document twin)\n")
for kk in ("SELECT", "DELETE"): P("- %s: base `%s`; PR `%s`" % (kk, tb.get(("SUMMARY", kk, ""), ["?"])[0], th.get(("SUMMARY", kk, ""), ["?"])[0]))
new = [k for k in th if k[0] != "SUMMARY" and k not in tb]; gone = [k for k in tb if k[0] != "SUMMARY" and k not in th]; same = [k for k in th if k[0] != "SUMMARY" and k in tb]
P("- differing shapes: base %d, PR %d; fixed (in base, gone on PR) %d; still differing %d; new on PR %d" % (len(tb) - 2, len(th) - 2, len(gone), len(same), len(new)))
P("\nStill differing on the PR (first 60):\n"); P("| kind | where | p | PR TS / DOC |"); P("|---|---|---|---|")
for k in same[:60]: P("| %s | `%s` | %s | %s |" % (k[0], k[1], k[2], " / ".join(th[k])))
P("\nNew on the PR:\n")
for k in new: P("- %s `%s` p=%s: %s" % (k[0], k[1], k[2], " / ".join(th[k])))
if not new: P("- (none)")
# Cypher
P("\n## #10559 Cypher cases (graph: a:L{id:0} with a self-loop and an edge to b:L{id:1}); expected = Neo4j 2026.08.1-community\n")
P(open(L + "/cytable.md").read() if os.path.exists(L + "/cytable.md") else "(cytable.md missing)")
def cmpset(name, S):
    f = "%s/cmp-%s-%s.txt" % (L, name, S)
    s = open(f).read() if os.path.exists(f) else ""
    ids = {l.split()[1] for l in s.splitlines() if l.startswith(("DIFF ", "ERRDIFF "))}
    return ids, (s.strip().splitlines() or ["?"])[-1], s
P("\n## Cypher differential vs Neo4j (hunt harness; Neo4j answers reused from the hunt, same pinned image)\n")
P("| query set | base summary | PR summary | differ on base, agree on PR | agree on base, differ on PR (new) |"); P("|---|---|---|---|---|")
newc = []
for name in ("issue559", "min", "min2", "cy"):
    ib, sb, _ = cmpset(name, B); ih, sh, sht = cmpset(name, T)
    P("| %s | %s | %s | %s | %s |" % (name, sb, sh, ", ".join(sorted(ib - ih)) or "-", ", ".join(sorted(ih - ib)) or "-"))
    if ih - ib: newc.append((name, sorted(ih - ib), sht))
for name, ids, sht in newc:
    P("\nNew differences in %s:\n```" % name)
    for i in ids:
        m = re.search(r"^(?:DIFF|ERRDIFF) %s .*?(?=^(?:DIFF|ERRDIFF|AGREE) |\Z)" % re.escape(i), sht, re.S | re.M)
        P(m.group(0).rstrip() if m else i)
    P("```")
open(H + "/results.md", "w").write("\n".join(out) + "\n")
print("results.md written,", len(out), "lines")
