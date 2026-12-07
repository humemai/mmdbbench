# REMOVE WHEN: the protocol-diff candidates of 2026-10-17 are filed or dropped.
# Builds queries-min.json: one minimal statement per candidate, repeated where the candidate is about instability.
import json
Q = []
def add(id, lang, q, params=None):
    Q.append(dict(id=id, lang=lang, q=q, phase="read", params=params or {}))
def P(t, v): return {"t": t, "v": v}
for i in range(1, 9):   # A: ORDER BY a BINARY property, the same statement eight times
    add(f"C_min_binasc_{i}", "cypher", "MATCH (n:PV) WHERE n.id IN [1, 2] RETURN n.id AS id ORDER BY n.c_bin")
    add(f"S_min_binasc_{i}", "sql", "SELECT id FROM Doc WHERE id IN [1, 2] ORDER BY c_bin")
for i in range(1, 5):
    add(f"C_min_bindesc_{i}", "cypher", "MATCH (n:PV) WHERE n.id IN [1, 2] RETURN n.id AS id ORDER BY n.c_bin DESC")
    add(f"S_min_bindesc_{i}", "sql", "SELECT id FROM Doc WHERE id IN [1, 2] ORDER BY c_bin DESC")
# B: a value with an offset: stored as, and matched by
add("S_min_tz_stored", "sql", "SELECT id, c_dtm FROM Doc WHERE id IN [1, 10] ORDER BY id")
add("C_min_tz_stored", "cypher", "MATCH (n:PV) WHERE n.id IN [1, 10] RETURN n.id AS id, n.c_dtm AS c_dtm ORDER BY id")
for k, v in (("plus0530", "2026-10-17T12:34:56.123+05:30"), ("utc0704", "2026-10-17T07:04:56.123+00:00")):
    add(f"S_min_tz_eq_{k}", "sql", "SELECT id FROM Doc WHERE c_dtm = {p1} ORDER BY id", {"p1": P("datetimetz", v)})
    add(f"C_min_tz_eq_{k}", "cypher", "MATCH (n:PV) WHERE n.c_dtm = $p1 RETURN n.id AS id ORDER BY id", {"p1": P("datetimetz", v)})
# C: a BINARY parameter: typed bytea, binary-format bytea, untyped text
add("S_min_bytea_eq", "sql", "SELECT id FROM Doc WHERE c_bin = {p1} ORDER BY id", {"p1": P("bytes", "0001feff")})
add("S_min_bytea_echo", "sql", "SELECT {p1} AS echo", {"p1": P("bytes", "0001feff")})
# D: HTTP non-finite doubles, E: DECIMAL below double range on Bolt
add("S_min_nonfinite", "sql", "SELECT id, c_double FROM Doc WHERE id IN [3, 4] ORDER BY id")
add("C_min_nonfinite", "cypher", "MATCH (n:PV) WHERE n.id IN [3, 4] RETURN n.id AS id, n.c_double AS c_double ORDER BY id")
add("S_min_decimal", "sql", "SELECT id, c_dec FROM Doc WHERE id IN [1, 13] ORDER BY id")
add("C_min_decimal", "cypher", "MATCH (n:PV) WHERE n.id IN [1, 13] RETURN n.id AS id, n.c_dec AS c_dec ORDER BY id")
json.dump(Q, open("queries-min.json", "w"), ensure_ascii=True)
print(len(Q))
