# check.py DB: reopen and look
import arcadedb as ab, sys
db = ab.open_database(sys.argv[1])
q = lambda s: db.query("sql", s).to_list()[0]["c"]
print("edge records", q("SELECT count(*) AS c FROM E"))
print("reachable", q("SELECT sum(outE('E').size()) AS c FROM V"))
for sfx in ("", " FIX", " FIX DELETE ORPHANS"):
    r = db.command("sql", "CHECK DATABASE" + sfx).to_list()[0]
    print(sfx or "(report)", "unreachableEdgeRecords", r["unreachableEdgeRecords"], "reconnectedEdges", r["reconnectedEdges"], "removedRecords", r["removedRecords"], "records", q("SELECT count(*) AS c FROM E"))
