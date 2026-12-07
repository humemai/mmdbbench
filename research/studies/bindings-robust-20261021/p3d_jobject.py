# REMOVE WHEN: the bindings robustness study (FINDINGS.md here) is read and #390/#391 are merged or dropped.
# Probe 3d: does forcing the return conversion inside the try (jpype.JObject(result, JObject)) turn the opaque PyExceptionProxy into a readable TypeError? (proposed fix for callbacks.py _function_callback)
import jpype, numpy as np, arcadedb_embedded as adb
from common import *
from arcadedb_embedded.type_conversion import convert_python_to_java
db = adb.create_database(fresh("p3d"))
for label, v in (("object()", object()), ("np.array", np.array([1, 2])), ("2**70", 2**70), ("lambda", lambda: 1), ("str", "x"), ("int", 3), ("None", None), ("list", [1, "a"]), ("dict", {"a": 1}), ("set", {1})):
    try:
        out = convert_python_to_java(v)
        out = None if out is None else jpype.JObject(out, jpype.JObject)
        res(f"3d.force_convert.{label}", "OBSERVED", f"ok -> {type(out).__name__}")
    except BaseException as e: res(f"3d.force_convert.{label}", "OBSERVED", f"raises {type(e).__name__}: {str(e)[:120]}")
db.close()
