"""Shared helpers for the 2026-10-14 bindings re-hunt probes (not a repro)."""
import math, os, shutil, tempfile, uuid
import datetime as dt
import arcadedb_embedded as arcade
from arcadedb_embedded.jvm import start_jvm

ROOT = os.path.expanduser("~/build-scratch/rehunt/dbs")
os.makedirs(ROOT, exist_ok=True)
_started = False


def jvm():
    global _started
    if not _started:
        start_jvm(heap_size="2g", jvm_args="-XX:MaxDirectMemorySize=512m")
        _started = True


def fresh_db(name=None):
    jvm()
    name = name or uuid.uuid4().hex[:10]
    path = os.path.join(ROOT, name)
    if os.path.exists(path):
        shutil.rmtree(path)
    return arcade.create_database(path), path


def exact(v):
    """A string that differs when the type or value differs."""
    if isinstance(v, dict):
        return "{" + ",".join(f"{exact(k)}:{exact(x)}" for k, x in v.items()) + "}"
    if isinstance(v, (list, tuple)):
        return type(v).__name__ + "[" + ",".join(exact(x) for x in v) + "]"
    if isinstance(v, (set, frozenset)):
        return "set{" + ",".join(sorted(exact(x) for x in v)) + "}"
    if isinstance(v, float):
        if math.isnan(v):
            return "float:nan"
        return f"float:{v!r}|{math.copysign(1, v)}"
    if isinstance(v, dt.datetime):
        return f"datetime:{v.isoformat()}|{v.tzinfo!r}"
    if isinstance(v, str):
        return "str:" + v.encode("utf-8", "surrogatepass").hex()
    return f"{type(v).__module__}.{type(v).__name__}:{v!r}"


def old_path(rs):
    """Rows the pre-#285 way: one Result.to_dict() each (RowAccess, converted in Python)."""
    return [r.to_dict() for r in rs]


def old_old_path(rs):
    """Rows property by property, no bridge at all."""
    out = []
    from arcadedb_embedded.type_conversion import convert_java_to_python
    for r in rs:
        jr = r._java_result
        out.append({str(n): convert_java_to_python(jr.getProperty(n)) for n in jr.getPropertyNames()})
    return out
