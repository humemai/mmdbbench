"""What does an async command with positional parameters store?"""
import sys
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from common import *
db, path = fresh_db("p17")
db.command("sql", "CREATE DOCUMENT TYPE Item")
ex = db.async_executor().set_parallel_level(1).set_commit_every(1)
for i in range(3):
    ex.command("sql", "INSERT INTO Item SET id = ?, name = ?", callback=lambda _r: None, args=(i, f"Item{i}"))
ex.wait_completion()
for i in range(2):
    ex.command("sql", "INSERT INTO Item SET id = :id, name = :name", callback=lambda _r: None, id=100 + i, name=f"Named{i}")
ex.wait_completion()
ex.close()
for r in db.query("sql", "SELECT id, name FROM Item").to_list():
    print({k: (type(v).__name__ + ":" + str(v)[:60]) for k, v in r.items()})
db.close()
