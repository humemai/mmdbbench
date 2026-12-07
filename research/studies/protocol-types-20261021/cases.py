# REMOVE WHEN: the protocol type differential of 2026-10-21 (README in run.sh) is read. Case list shared by Ref.java and wire.py -> cases.json.
# Each case: t = property type, n = case name, s = scalar text (parsed per type) or j = JSON structure for LIST/MAP/EMBEDDED.
import json, sys
C = []
def add(t, n, s=None, j=None):
    C.append({"t": t, "n": n, **({"s": s} if s is not None else {}), **({"j": j} if j is not None else {})})
for s in ("true", "false"): add("BOOLEAN", s, s)
for s in ("127", "-128", "0"): add("BYTE", "b" + s, s)
for s in ("32767", "-32768"): add("SHORT", "s" + s, s)
for s in ("2147483647", "-2147483648"): add("INTEGER", "i" + s, s)
for s in ("9223372036854775807", "-9223372036854775808", "9007199254740993", "-9007199254740993"): add("LONG", "l" + s, s)
for n, s in (("max", "3.4028235E38"), ("minpos", "1.4E-45"), ("negzero", "-0.0"), ("nan", "NaN"), ("inf", "Infinity"), ("ninf", "-Infinity"), ("p1", "0.1"), ("f24", "16777217")): add("FLOAT", n, s)
for n, s in (("max", "1.7976931348623157E308"), ("minpos", "4.9E-324"), ("negzero", "-0.0"), ("nan", "NaN"), ("inf", "Infinity"), ("ninf", "-Infinity"), ("p1", "0.1"), ("e17", "1.0E17"), ("p2_53", "9007199254740993")): add("DOUBLE", n, s)
for n, s in (("hp", "1234567890.123456789012345678901234567890"), ("neg_tiny", "-0.000000000000000000000000000001"), ("big", "123456789012345678901234567890123456789"),
             ("scale", "0.10"), ("exp", "1E+30"), ("zero_scale", "0.000"), ("int", "42"), ("d15", "123456789.123456"), ("d17", "1234567890.1234567"), ("d18", "1.00000000000000005"), ("d19", "0.1234567890123456789")): add("DECIMAL", n, s)
for n, s in (("ascii", "hello"), ("empty", ""), ("nonbmp", "a\U0001F600b\U0001D4E7"), ("ctl", "l1\nl2\t\"q\" \\ \u0001"), ("nul", "a\u0000b"), ("nfd", "é"), ("numeric_text", "123"), ("bool_text", "true")): add("STRING", n, s)
for n, s in (("bytes", "00ff7f80"), ("empty", ""), ("ascii", "48656c6c6f")): add("BINARY", n, s)
for s in ("2020-01-02", "1969-12-31", "1000-01-01", "0001-01-01", "9999-12-31", "1900-02-28"): add("DATE", s, s)
for n, s in (("ms", "2020-01-02T03:04:05.123"), ("pre1970", "1969-12-31T23:59:59.999"), ("pre1970_001", "1969-12-31T23:59:59.001"), ("sub_ms", "2020-01-02T03:04:05.123456789"),
             ("y1900", "1900-01-01T00:00:00"), ("y1000", "1000-01-01T00:00:00.5")): add("DATETIME", n, s)
for n, s in (("sec", "2020-01-02T03:04:05"), ("pre1970", "1969-12-31T23:59:59"), ("sub_sec", "2020-01-02T03:04:05.999")): add("DATETIME_SECOND", n, s)
for n, s in (("us", "2020-01-02T03:04:05.123456"), ("pre1970", "1969-12-31T23:59:59.999999"), ("sub_us", "2020-01-02T03:04:05.123456789")): add("DATETIME_MICROS", n, s)
for n, s in (("ns", "2020-01-02T03:04:05.123456789"), ("pre1970", "1969-12-31T23:59:59.999999999"), ("max", "2262-04-11T23:47:16.854775807"), ("min", "1677-09-21T00:12:43.145224192")): add("DATETIME_NANOS", n, s)
add("LIST", "ints", j=[1, 2, 3]); add("LIST", "empty", j=[]); add("LIST", "mixed", j=[1, "a", None, True, 1.5])
add("LIST", "nested", j=[[1, [2]], {"a": [1, 2]}]); add("LIST", "big", j=[9007199254740993, 2147483648]); add("LIST", "str", j=["a\U0001F600", ""]); add("LIST", "negzero", j=[-0.0])
add("MAP", "a1", j={"a": 1}); add("MAP", "empty", j={}); add("MAP", "nested", j={"a": {"b": [1, 2, {"c": None}]}}); add("MAP", "mixed", j={"k": 1.5, "s": "x", "t": True, "n": None})
add("MAP", "ukey", j={"é\U0001F600": 1}); add("MAP", "big", j={"x": 9007199254740993})
add("EMBEDDED", "emb", j={"@type": "EmbT", "a": 1, "b": "x"})
json.dump(C, open(sys.argv[1] if len(sys.argv) > 1 else "cases.json", "w"), ensure_ascii=True, indent=0)
print(len(C), "cases")
