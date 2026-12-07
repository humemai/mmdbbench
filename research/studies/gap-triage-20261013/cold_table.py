# REMOVE WHEN: the gap-triage-20261013 findings are filed or closed.
"""cold_table.py: writes extra_tables.md (appended to SUMMARY.md by build_summary.py) from hunt/out/cold-<jdk>-<first>-<i>.txt (Cold.java output)."""
import glob, os, re, statistics, collections
HERE = os.path.dirname(os.path.abspath(__file__))
d = collections.defaultdict(lambda: collections.defaultdict(list))
for f in glob.glob(os.path.join(HERE, "hunt/out/cold-*-*-*.txt")):
    m = re.search(r"cold-(\d+)-(cypher|sql)-\d+\.txt", f)
    if not m: continue
    for line in open(f):
        if line.startswith("first="):
            for k, v in re.findall(r"(\w[\w#]*)=([\d.]+)", line):
                d[(m.group(1), m.group(2))][k].append(float(v))
out = ["### Cold first statement in a fresh JVM (hunt/Cold.java, 10k vertices, cores 10-11, one 1 GiB container per JVM; relative figures only)\n",
       "| JDK | first statement | JVMs | open ms | first statement ms | second ms | 20th ms | classes loaded by the 20 statements | then the other language, first call ms |", "|---|---|---|---|---|---|---|---|---|"]
for (jdk, first), v in sorted(d.items()):
    p = "cy" if first == "cypher" else "sql"
    other = "then_sql#1" if first == "cypher" else "then_opencypher#1"
    med = lambda k: statistics.median(v[k]) if v.get(k) else float("nan")
    out.append("| %s | %s | %d | %.4g | %.4g | %.3g | %.3g | %d | %.4g |" % (jdk, first, len(v["open_ms"]), med("open_ms"), med(p + "#1"), med(p + "#2"), med(p + "#20"), med("classes_after_20"), med(other)))
open(os.path.join(HERE, "extra_tables.md"), "w").write("\n".join(out) + "\n")
