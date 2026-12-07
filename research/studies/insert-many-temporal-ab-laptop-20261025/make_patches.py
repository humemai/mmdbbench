#!/usr/bin/env python3
"""REMOVE WHEN: the insert-many-temporal-ab-laptop study is finished. make_patches.py: writes the prototype (arm B) files into patches/ from the pristine unzipped wheels and the repo's DocumentBatcher.java at 78e97b1cff.
Prototype = insert_many keeps a 10,000-row chunk on the bulk JSON path when its values are, besides the usual JSON scalars, TOP-LEVEL datetime / date / Decimal / bytes / bytearray (exact types) or numpy int / float / bool scalars:
the rows are written with tagged values ({"\\u0001": [kind, payload]}, kinds T D n b: the tags the native Json.java already decodes) and the Java side (native: Json.java as shipped; JVM: DocumentBatcher.fill, new) decodes them to the
SAME Java objects the per-row path builds (LocalDateTime, LocalDate, BigDecimal, byte[]). Anything else still goes the old way (nested, NaN, big ints, ...)."""
import os, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); BASE = os.path.expanduser("~/build-scratch/insert-many-temporal-ab/x")
def rd(p): return open(p).read()
def wr(p, s): os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "w").write(s)
def sub(s, old, new):
    assert s.count(old) == 1, (s.count(old), old[:60]); return s.replace(old, new)
TC = '''

# ---------------------------------------------------------------------------
# insert_many with a date-time, date, Decimal or bytes value (prototype of the insert-many-temporal study)
#
# json_bulk_dumps refuses these (json.dumps cannot encode them), so one such value used to send the whole 10,000-row chunk down the per-row
# path. They can cross as TAGGED values, {"\\u0001": [kind, payload]}, which the engine side decodes to the objects the per-row path builds.

import datetime as _dtmod
import decimal as _decmod

try:  # numpy is optional
    import numpy as _np_tc
except ImportError:  # pragma: no cover
    _np_tc = None

_TAGGED_TYPES = frozenset((_dtmod.datetime, _dtmod.date, _decmod.Decimal, bytes, bytearray))


def bulk_tag_default(value: Any) -> Any:
    """json.dumps hook of json_bulk_dumps_tagged: the tagged forms (kinds T D n b) and plain numbers for numpy scalars."""
    kind = type(value)
    if kind is _dtmod.datetime:
        utc = value.astimezone(_dtmod.timezone.utc).replace(tzinfo=None) if value.utcoffset() is not None else value
        return {"\\u0001": ["T", utc.isoformat()]}
    if kind is _dtmod.date:
        return {"\\u0001": ["D", value.isoformat()]}
    if kind is _decmod.Decimal:
        return {"\\u0001": ["n", str(value)]}
    if kind is bytes or kind is bytearray:
        import base64

        return {"\\u0001": ["b", base64.b64encode(bytes(value)).decode("ascii")]}
    if _np_tc is not None:
        if isinstance(value, _np_tc.bool_):
            return bool(value)
        if isinstance(value, _np_tc.integer):
            return int(value)
        if isinstance(value, _np_tc.floating):
            return float(value)
    raise TypeError(f"cannot encode {kind.__name__} for the bulk JSON path")


def json_bulk_dumps_tagged(rows: Any, default: Any) -> str:
    """json_bulk_dumps that also lets TOP-LEVEL datetime, date, Decimal, bytes, bytearray (exact types) and numpy int, float, bool scalars through,
    written by `default` (bulk_tag_default). Raises TypeError/ValueError exactly where json_bulk_dumps does for every other value (nested
    containers holding such values included), so the caller falls back to the per-row path as before."""
    int_min, int_max = _INT64_MIN, _INT64_MAX
    for row in rows:
        for key in row:
            if type(key) is not str:
                raise ValueError("a non-str key cannot go through the JSON bulk path")
        for value in row.values():
            kind = type(value)
            if kind is str:
                if not value.isascii() and not _str_survives_json(value):
                    raise ValueError("a string with a lone surrogate cannot go through the JSON bulk path")
            elif kind is int:
                if not int_min <= value <= int_max:
                    raise ValueError(f"an integer beyond 64 bits cannot go through the JSON bulk path: {value}")
            elif kind is float or kind is bool or value is None:
                continue
            elif kind in _TAGGED_TYPES:
                if kind is _decmod.Decimal and not value.is_finite():
                    raise ValueError("a non-finite Decimal cannot go through the JSON bulk path")
            elif _np_tc is not None and kind.__module__ == "numpy" and isinstance(value, (_np_tc.integer, _np_tc.floating, _np_tc.bool_)):
                if isinstance(value, _np_tc.integer) and not int_min <= int(value) <= int_max:
                    raise ValueError("a numpy integer beyond 64 bits cannot go through the JSON bulk path")
                if isinstance(value, _np_tc.floating) and not math.isfinite(float(value)):
                    raise ValueError("NaN and Infinity cannot go through the JSON bulk path")
            else:
                _json_bulk_check(value)
    return json.dumps(rows, allow_nan=False, default=default)
'''
for tree, pkg in (("jvm-A", "arcadedb_embedded"), ("native-A", "arcadedb_native")):
    s = rd(f"{BASE}/{tree}/{pkg}/type_conversion.py")
    wr(f"{H}/patches/{tree[:-2]}/{pkg}/type_conversion.py", s.rstrip("\n") + "\n" + TC)
# JVM core.py
s = rd(f"{BASE}/jvm-A/arcadedb_embedded/core.py")
s = sub(s, "    json_bulk_dumps,\n", "    bulk_tag_default,\n    json_bulk_dumps,\n    json_bulk_dumps_tagged,\n")
s = sub(s, '''        try:
            payload = json_bulk_dumps(split[0] if split else chunk)
        except (TypeError, ValueError):
            # Values the JSON text cannot carry unchanged (numpy integer''', '''        try:
            payload = json_bulk_dumps(split[0] if split else chunk)
        except (TypeError, ValueError):
            try:  # a top-level datetime, date, Decimal, bytes or numpy scalar: tagged values, decoded by DocumentBatcher.fill
                payload = json_bulk_dumps_tagged(split[0] if split else chunk, bulk_tag_default)
            except (TypeError, ValueError):
                payload = None
        if payload is None:
            # Values the JSON text cannot carry unchanged (numpy integer''')
wr(f"{H}/patches/jvm/arcadedb_embedded/core.py", s)
# native database.py
s = rd(f"{BASE}/native-A/arcadedb_native/_native/database.py")
s = sub(s, "from ..type_conversion import json_bulk_dumps\n", "from ..type_conversion import bulk_tag_default, json_bulk_dumps, json_bulk_dumps_tagged\n")
s = sub(s, '''            try:
                payload = json_bulk_dumps(chunk)
            except (TypeError, ValueError):
                payload = None
''', '''            try:
                payload = json_bulk_dumps(chunk)
            except (TypeError, ValueError):
                try:  # a top-level datetime, date, Decimal, bytes or numpy scalar: tagged values (Json.java decodes them)
                    payload = json_bulk_dumps_tagged(chunk, bulk_tag_default)
                except (TypeError, ValueError):
                    payload = None
''')
wr(f"{H}/patches/native/arcadedb_native/_native/database.py", s)
# Java
j = subprocess.run(["git", "-C", os.path.expanduser("~/repos/humemai/arcadedb-embedded-python"), "show", "78e97b1cff:bindings/python/src/java/com/arcadedb/python/DocumentBatcher.java"], capture_output=True, text=True, check=True).stdout
j = sub(j, '''    for (final Map.Entry<String, Object> entry : row.toMap().entrySet())
      doc.set(entry.getKey(), entry.getValue());
    if (vectorNames != null)''', '''    for (final Map.Entry<String, Object> entry : row.toMap().entrySet())
      doc.set(entry.getKey(), untag(entry.getValue()));
    if (vectorNames != null)''')
j = sub(j, '''  private static void fill(final MutableDocument doc, final JSONObject row,''', '''  /**
   * A tagged value from the Python side, {"\\u0001": [kind, payload]}: T LocalDateTime (UTC wall clock), D LocalDate, n BigDecimal, b byte[] (base64): the objects the per-row path
   * (type_conversion.convert_python_to_java) builds. Anything else is returned unchanged.
   */
  private static Object untag(final Object v) {
    if (v instanceof Map<?, ?> m && m.size() == 1 && m.get("\\u0001") instanceof java.util.List<?> t && t.size() == 2 && t.get(0) instanceof String kind
        && t.get(1) instanceof String s) {
      switch (kind) {
      case "T":
        return java.time.LocalDateTime.parse(s);
      case "D":
        return java.time.LocalDate.parse(s);
      case "n":
        return new java.math.BigDecimal(s);
      case "b":
        return java.util.Base64.getDecoder().decode(s);
      default:
        throw new IllegalArgumentException("unknown value tag " + kind);
      }
    }
    return v;
  }

  private static void fill(final MutableDocument doc, final JSONObject row,''')
wr(f"{H}/patches/java/DocumentBatcher.java", j)
print("patches written")
