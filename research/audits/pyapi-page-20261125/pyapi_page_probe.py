import arcadedb

db = arcadedb.create_database("probe")
for s in ["CREATE VERTEX TYPE Author", "CREATE VERTEX TYPE Book", "CREATE EDGE TYPE WROTE", "CREATE PROPERTY Author.id LONG", "CREATE INDEX ON Author (id) UNIQUE"]:
    db.command("sql", s)


def reset():
    db.command("sql", "DELETE FROM WROTE")
    db.command("sql", "DELETE FROM Author")
    db.command("sql", "DELETE FROM Book")
    for i, n in enumerate(["Ann", "Ben", "Cat"], 1):
        db.command("sql", "CREATE VERTEX Author SET id = ?, name = ?", i, n)
    for i, t in enumerate(["Dune", "Emma"], 1):
        db.command("sql", "CREATE VERTEX Book SET id = ?, title = ?", i, t)
    for a, b in [("Ann", "Dune"), ("Ann", "Emma"), ("Ben", "Emma")]:
        db.command("sql", "CREATE EDGE WROTE FROM (SELECT FROM Author WHERE name = ?) TO (SELECT FROM Book WHERE title = ?)", a, b)


def count(t):
    return db.query("sql", f"SELECT count(*) AS n FROM {t}").first().get("n")


def trial(label, stmt, *params, query=False):
    reset()
    try:
        r = (db.query if query else db.command)("sql", stmt, *params)
        rows = r.to_list() if r is not None else None
        print(f"OK   {label}: authors={count('Author')} books={count('Book')} edges={count('WROTE')} rows={str(rows)[:90]}")
    except Exception as e:
        print(f"FAIL {label}: {type(e).__name__}: {str(e).splitlines()[0][:110]}")


reset()
rid = db.query("sql", "SELECT FROM Author WHERE name = 'Ann'").first().get_rid()
brid = db.query("sql", "SELECT FROM Book WHERE title = 'Emma'").first().get_rid()
print("rid type", type(rid).__name__, rid)
trial("delete vertex by FROM", "DELETE FROM Author WHERE name = ?", "Ann")
trial("DELETE VERTEX FROM", "DELETE VERTEX FROM Author WHERE name = 'Ann'")
trial("DELETE VERTEX type", "DELETE VERTEX Author WHERE name = 'Ann'")
reset(); rid = db.query("sql", "SELECT FROM Author WHERE name = 'Ann'").first().get_rid()
try:
    db.command("sql", f"DELETE FROM {rid}"); print("OK   delete by rid in FROM", count("Author"), count("WROTE"))
except Exception as e:
    print("FAIL delete by rid in FROM", str(e)[:120])
reset(); rid = db.query("sql", "SELECT FROM Author WHERE name = 'Ann'").first().get_rid()
try:
    db.command("sql", "DELETE FROM Author WHERE @rid = ?", rid); print("OK   delete @rid param", count("Author"), count("WROTE"))
except Exception as e:
    print("FAIL delete @rid param", str(e)[:120])
trial("DELETE EDGE type FROM TO", "DELETE EDGE WROTE FROM (SELECT FROM Author WHERE name = 'Ann') TO (SELECT FROM Book WHERE title = 'Emma')")
trial("delete edges by out/in props", "DELETE FROM WROTE WHERE out.name = ? AND in.title = ?", "Ann", "Emma")
trial("delete all edges of one vertex", "DELETE FROM WROTE WHERE out.name = ?", "Ann")
reset(); rid = db.query("sql", "SELECT FROM Author WHERE name = 'Ann'").first().get_rid(); brid = db.query("sql", "SELECT FROM Book WHERE title = 'Emma'").first().get_rid()
try:
    db.command("sql", "DELETE FROM WROTE WHERE @out = ? AND @in = ?", rid, brid); print("OK   delete by @out/@in", count("WROTE"))
except Exception as e:
    print("FAIL @out/@in", str(e)[:150])
trial("toLowerCase", "SELECT name FROM Author WHERE name.toLowerCase() = ?", "ann", query=True)
trial("lower()", "SELECT name FROM Author WHERE lower(name) = 'ann'", query=True)
trial("toUpperCase", "SELECT name.toUpperCase() AS u FROM Author WHERE name = 'Ann'", query=True)
trial("IN ? with list wrapped", "SELECT name FROM Author WHERE id IN ? ORDER BY id", [[1, 2]], query=True)
trial("IN :ids dict", "SELECT name FROM Author WHERE id IN :ids ORDER BY id", {"ids": [1, 2]}, query=True)
trial("IN ? bare list", "SELECT name FROM Author WHERE id IN ? ORDER BY id", [1, 2], query=True)
trial("delete IN :ids", "DELETE FROM Author WHERE id IN :ids", {"ids": [1, 2]})
for s in ["CREATE VERTEX TYPE Author IF NOT EXISTS", "CREATE PROPERTY Author.name IF NOT EXISTS STRING", "CREATE INDEX IF NOT EXISTS ON Author (id) UNIQUE", "CREATE EDGE TYPE WROTE IF NOT EXISTS", "CREATE PROPERTY Author.name STRING", "CREATE VERTEX TYPE Author"]:
    try:
        db.command("sql", s); db.command("sql", s); print("OK  ", s)
    except Exception as e:
        print("FAIL", s, "|", str(e).splitlines()[0][:120])
db.close()
