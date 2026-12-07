"""insert_columns refuses a commit_every beyond 32 bits, which insert_many accepts for the same job (one transaction)."""
import os
import tempfile

import arcadedb_embedded as arcade
import numpy as np
from arcadedb_embedded.jvm import start_jvm

start_jvm(heap_size="1g")
db = arcade.create_database(os.path.join(tempfile.mkdtemp(prefix="ce-"), "db"))
db.command("sql", "CREATE DOCUMENT TYPE C")
for commit_every in (2**31 - 1, 2**31, 10**10):
    for name, call in [
        ("insert_many", lambda ce: db.insert_many("C", [{"i": 1}] * 5, commit_every=ce)),
        ("insert_columns", lambda ce: db.insert_columns("C", {"i": np.arange(5)}, commit_every=ce)),
    ]:
        try:
            result = f"inserted {call(commit_every)}"
        except Exception as e:
            result = f"{type(e).__name__}: {str(e)[:60]}"
        print(f"{name:15s} commit_every={commit_every:<12d} {result}")
db.close()
