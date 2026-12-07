import json
import re
import subprocess
import sys

raw = subprocess.check_output(["gh", "issue", "view", "13760", "-R", "ArcadeData/arcadedb", "--json", "body"])
body = json.loads(raw)["body"].replace("\r\n", "\n")
blocks = re.findall(r"```java\n(.*?)```", body, re.S)
full = [b for b in blocks if "class PostgresFollowerBatchRollbackIT" in b]
assert len(full) == 1, len(full)
src = full[0]
assert src.count("class PostgresFollowerBatchRollbackIT ") == 1
src = src.replace("class PostgresFollowerBatchRollbackIT ", "class Repro13760IT ")
with open(sys.argv[1], "w") as out:
    out.write(src)
print("lines", src.count("\n"))
