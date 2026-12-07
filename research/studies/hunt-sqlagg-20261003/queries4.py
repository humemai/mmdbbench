"""Round 4: the tail of ORDER BY (where NULLs land) in SQL and Cypher, with and without LIMIT, on every layout."""
Q = []


def add(name, arc, duck=None, mode="set", types="ALL", lang="sql", cols=None):
    Q.append((name, lang, mode, types, ",".join(cols), arc, duck if duck is not None else arc))


for key in ["k", "i", "d", "dec", "s", "g", "b", "m", "l"]:
    # SQL: NULL first ascending, last descending
    add(f"t_{key}_asc_tail", f"SELECT {key} AS v FROM {{T}} ORDER BY {key} SKIP 59000", f"SELECT {key} AS v FROM {{T}} ORDER BY {key} ASC NULLS FIRST OFFSET 59000", mode="ord", cols=["v"])
    add(f"t_{key}_desc_tail", f"SELECT {key} AS v FROM {{T}} ORDER BY {key} DESC SKIP 59000", f"SELECT {key} AS v FROM {{T}} ORDER BY {key} DESC NULLS LAST OFFSET 59000", mode="ord", cols=["v"])
    add(f"t_{key}_desc_tail_lim", f"SELECT {key} AS v FROM {{T}} ORDER BY {key} DESC SKIP 59000 LIMIT 500", f"SELECT {key} AS v FROM {{T}} ORDER BY {key} DESC NULLS LAST LIMIT 500 OFFSET 59000", mode="ord", cols=["v"])
    add(f"t_{key}_asc_head_nulls", f"SELECT {key} AS v FROM {{T}} ORDER BY {key} LIMIT 5000", f"SELECT {key} AS v FROM {{T}} ORDER BY {key} ASC NULLS FIRST LIMIT 5000", mode="ord", cols=["v"])
    # Cypher: NULL last ascending, first descending
    add(f"cyt_{key}_asc_tail", f"MATCH (n:{{T}}) RETURN n.{key} AS v ORDER BY v SKIP 59000", f"SELECT {key} AS v FROM {{T}} ORDER BY {key} ASC NULLS LAST OFFSET 59000", lang="opencypher", mode="ord", cols=["v"])
    add(f"cyt_{key}_asc_tail_lim", f"MATCH (n:{{T}}) RETURN n.{key} AS v ORDER BY v SKIP 55000 LIMIT 5000", f"SELECT {key} AS v FROM {{T}} ORDER BY {key} ASC NULLS LAST LIMIT 5000 OFFSET 55000", lang="opencypher", mode="ord", cols=["v"])
    add(f"cyt_{key}_desc_head", f"MATCH (n:{{T}}) RETURN n.{key} AS v ORDER BY v DESC LIMIT 5000", f"SELECT {key} AS v FROM {{T}} ORDER BY {key} DESC NULLS FIRST LIMIT 5000", lang="opencypher", mode="ord", cols=["v"])
    add(f"cyt_{key}_desc_tail", f"MATCH (n:{{T}}) RETURN n.{key} AS v ORDER BY v DESC SKIP 59000", f"SELECT {key} AS v FROM {{T}} ORDER BY {key} DESC NULLS FIRST OFFSET 59000", lang="opencypher", mode="ord", cols=["v"])
    add(f"cyt_{key}_where_tail", f"MATCH (n:{{T}}) WHERE n.k2 = 1 RETURN n.{key} AS v ORDER BY v SKIP 11000", f"SELECT {key} AS v FROM {{T}} WHERE k2 = 1 ORDER BY {key} ASC NULLS LAST OFFSET 11000", lang="opencypher", mode="ord", cols=["v"])
add("cyt_id_k_tail", "MATCH (n:{T}) RETURN n.id AS id, n.k AS k ORDER BY k, id SKIP 59000", "SELECT id AS id, k AS k FROM {T} ORDER BY k NULLS LAST, id OFFSET 59000", lang="opencypher", mode="ord", cols=["id", "k"])
add("t_id_k_tail", "SELECT id AS id, k AS k FROM {T} ORDER BY k DESC, id SKIP 59000", "SELECT id AS id, k AS k FROM {T} ORDER BY k DESC NULLS LAST, id OFFSET 59000", mode="ord", cols=["id", "k"])

with open("queries4.tsv", "w", encoding="utf-8") as f:
    for q in Q:
        f.write("\t".join(q) + "\n")
print(len(Q), "queries")
