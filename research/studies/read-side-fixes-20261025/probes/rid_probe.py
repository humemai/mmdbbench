import sys, tempfile, os
import arcadedb_embedded as adb
d = tempfile.mkdtemp()
db = adb.create_database(os.path.join(d, "p"))
db.command("sql", "CREATE VERTEX TYPE V")
db.command("sql", "CREATE DOCUMENT TYPE D")
db.command("sql", "CREATE PROPERTY V.link LINK")
db.command("sql", "CREATE EDGE TYPE E")
with db.transaction():
    a = db.command("sql", "CREATE VERTEX V SET n=1").first()
    b = db.command("sql", "CREATE VERTEX V SET n=2").first()
    db.command("sql", "CREATE EDGE E FROM (SELECT FROM V WHERE n=1) TO (SELECT FROM V WHERE n=2)").close()
    db.command("sql", "UPDATE V SET link = (SELECT @rid FROM V WHERE n=2) WHERE n=1").close()
    db.command("sql", "INSERT INTO D SET n=3").close()
def show(label, v):
    print(f"{label:34s} {type(v).__module__}.{type(v).__name__:12s} {v!r}")
r = db.query("sql", "SELECT @rid AS r, @rid, link, @type FROM V WHERE n=1").first()
show("row.get('r')", r.get("r"))
show("row.get('@rid')", r.get("@rid"))
show("row.get('link')", r.get("link"))
show("row['r'] via to_dict", r.to_dict().get("r"))
show("to_list()[0]['r']", db.query("sql", "SELECT @rid AS r FROM V WHERE n=1").to_list()[0]["r"])
show("result.get_rid()", r.get_rid())
rec = db.lookup_by_rid(r.get_rid())
show("record.get_rid()", rec.get_rid())
try: show("record.get_identity()", rec.get_identity())
except Exception as e: print("get_identity", type(e).__name__, e)
show("record.get('link')", rec.get("link"))
show("record.to_dict()['link']", rec.to_dict().get("link"))
for t in ("SELECT outE() AS es, out() AS vs FROM V WHERE n=1", "SELECT out('E').@rid AS rs FROM V WHERE n=1", "SELECT expand(out()) FROM V WHERE n=1"):
    row = db.query("sql", t).first()
    for k in row.get_property_names():
        v = row.get(k)
        show(t[:20]+" "+k, v)
        if isinstance(v,(list,tuple)) and v: show("   elem", v[0])
v = db.lookup_by_rid(r.get_rid())
try:
    show("vertex.get_out_edges()", list(v.get_out_edges())[0])
except Exception as e: print("get_out_edges", type(e).__name__, e)
try:
    e0 = list(v.get_out_edges())[0]
    show("edge.get_out()", e0.get_out()); show("edge.get_in()", e0.get_in())
except Exception as e: print("edge ", type(e).__name__, e)
# RID as param
show("param", db.query("sql", "SELECT FROM V WHERE @rid = ?", r.get("r")).first().get("n"))
db.close()
