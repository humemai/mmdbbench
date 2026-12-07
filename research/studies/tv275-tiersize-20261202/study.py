import hashlib
import os
import sys

H = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, H)
from common import drive  # noqa: E402

label, out = sys.argv[1:]
E = os.environ
for path, want in ((E["TS_JAR"], E["TS_JAR_SHA256"]),):
    with open(path, "rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != want:
            raise SystemExit(f"{path} differs from its pin")
for line in open(os.path.join(H, "data.sha256")):
    want, path = line.split()
    with open(path, "rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != want:
            raise SystemExit(f"{path} differs from data.sha256")
smoke = label == "smoke"
sizes = [500, 2000] if smoke else [500, 1000, 2000, 5000, 8000, 10000, 20000]
data = {"gen384": ["--data", "gen", "--dim", "384"], "db768": ["--data", E["TS_DB768"]], "db1536": ["--data", E["TS_DB1536"]]}
cells = [f"{d}.{n}" for n in sizes for d in data]


def argv_of(cell, arm, n, result):
    d, rows = cell.split(".")
    extra = ["--warmup-s", "1", "--arm-s", "0.05", "--passes", "1", "--queries", "200"] if smoke else []
    return [os.path.join(E["TS_JDK"], "bin", "java"), "-Xms2g", "-Xmx2g", "-XX:+UseG1GC", "-XX:+ExitOnOutOfMemoryError",
            "--add-modules", "jdk.incubator.vector", "-cp", E["TS_JAR"], "ai.humem.tiervec.TierSizes", *data[d],
            "--rows", rows, "--round", str(n), "--out", result, *extra]


if smoke:
    drive(out, cells, ["jvm"], argv_of, 1, 1, 0.3)
else:
    drive(out, cells, ["jvm"], argv_of, 8, 10, 1.8)
