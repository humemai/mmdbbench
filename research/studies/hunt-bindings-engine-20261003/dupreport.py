import re, glob, sys
rows = {}
for f in sorted(glob.glob("out/gh-search*.txt")):
    kind = None
    for line in open(f):
        line = line.rstrip("\n")
        if line.startswith("###"):
            kind = line.split(":")[0].replace("### ", "")
            continue
        m = re.match(r"#(\d+) (\w+) (\d{4}-\d\d-\d\d) (.*)", line)
        if m:
            rows[int(m.group(1))] = (m.group(2), m.group(3), m.group(4), kind)
pats = {
 3: r"datetime|DATETIME|micro|nanos|pre-1970|1969|negative|epoch|toward zero|floor",
 9: r"closed|\bclose\b|after close|corrupt|swallow|DatabaseIsClosed|empty record|stale",
 13: r"GraphBatch|createVertex|chunk|cache",
 14: r"createVertices|left open|leak|rollback|resolve the transaction|transaction they opened",
 16: r"byte\[\]|BINARY|identity|\[B@|toString|bytes",
 19: r"createProperty|CREATE PROPERTY|unknown type|NullPointer|property type",
 20: r"NaN|Infinity|non.?finite",
 22: r"byte|primitive|\[B@|\[F@|array",
 8: r"time ?zone|timezone|systemDefault|LocalDate|\bDATE\b|toJSON|epoch",
}
n = int(sys.argv[1])
rx = re.compile(pats[n], re.I)
for num in sorted(rows):
    st, d, t, k = rows[num]
    if rx.search(t) and not re.search(r"bump|deps|dependabot", t, re.I):
        print(f"#{num} {st} {d} {t[:140]}")
