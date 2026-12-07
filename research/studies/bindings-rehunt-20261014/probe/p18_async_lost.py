"""Which positional async commands are stored? (id i for i in range(N), parallel level 1, commit_every 1)"""
import sys
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from common import *
db, path = fresh_db("p18")
db.command("sql", "CREATE DOCUMENT TYPE Item")
errs = []
ex = db.async_executor().set_parallel_level(1).set_commit_every(1)
ex.on_error(errs.append)
N = int(sys.argv[1]) if len(sys.argv) > 1 else 10
for i in range(N):
    ex.command("sql", "INSERT INTO Item SET id = ?, name = ?", callback=lambda _r: None, args=(i, f"Item{i}"))
ex.wait_completion(); ex.close()
ids = sorted(int(r["id"]) for r in db.query("sql", "SELECT id FROM Item").to_list())
print("submitted", N, "stored", len(ids), "missing", sorted(set(range(N)) - set(ids)), "errors", len(errs))
# same with named parameters
db.command("sql", "DELETE FROM Item") if False else None
db.command("sql", "CREATE DOCUMENT TYPE Item2")
ex = db.async_executor().set_parallel_level(1).set_commit_every(1)
for i in range(N):
    ex.command("sql", "INSERT INTO Item2 SET id = :id", callback=lambda _r: None, id=i)
ex.wait_completion(); ex.close()
ids = sorted(int(r["id"]) for r in db.query("sql", "SELECT id FROM Item2").to_list())
print("named: submitted", N, "stored", len(ids), "missing", sorted(set(range(N)) - set(ids)))
db.close()
