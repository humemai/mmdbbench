"""Ask the ENGINE which build it is, from inside an image (run with python in the container).

Prints what the JVM loaded, not what a file name or a plan claims:
com.arcadedb.Constants version/buildNumber/timestamp, the jar the engine's
LocalDatabase class was actually loaded from (a shaded jar earlier on the
classpath would show up here), the JVM version, the wheel's package version,
and a round-trip SQL query so the database really opened.
"""
import hashlib
import os
import tempfile
from importlib.metadata import version

import arcadedb_embedded as arcadedb

d = tempfile.mkdtemp(prefix="proof_")
db = arcadedb.create_database(os.path.join(d, "p"))
import jpype  # noqa: E402  (the JVM is up once a database exists)

C = jpype.JClass("com.arcadedb.Constants")
LD = jpype.JClass("com.arcadedb.database.LocalDatabase")
System = jpype.JClass("java.lang.System")
src = str(LD.class_.getProtectionDomain().getCodeSource().getLocation())
jar = src.replace("file:", "")
sha = hashlib.sha256(open(jar, "rb").read()).hexdigest() if os.path.isfile(jar) else "?"
db.command("sql", "CREATE DOCUMENT TYPE P")
with db.transaction():
    db.command("sql", "INSERT INTO P SET x = 1")
n = list(db.query("sql", "SELECT count(*) AS n FROM P"))[0].get("n")
print("package_version      ", version("arcadedb-embedded"))
print("engine getVersion    ", C.getVersion())
print("engine getBuildNumber", C.getBuildNumber())
print("engine getTimestamp  ", C.getTimestamp())
print("LocalDatabase from   ", src)
print("that jar sha256      ", sha)
print("java.version         ", System.getProperty("java.version"), System.getProperty("java.vm.version"))
jars = sorted(os.listdir(os.path.dirname(jar)))
print("jars in wheel        ", len(jars), "shaded:", [j for j in jars if "shaded" in j])
print("roundtrip count      ", n)
db.close()
