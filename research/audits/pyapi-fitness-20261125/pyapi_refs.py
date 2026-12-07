"""Reference solutions: for every task and arm family a complete Python script, written by hand, executed by pyapi_gold.py through the SAME
sandbox and scorer as a model's script. Three families of bodies: `rel` (sqlite3 and duckdb share the SQL and differ in header and footer),
`lbug` (openCypher on LadybugDB) and `adb` (ArcadeDB SQL; every write is inside `with db.transaction():`, which both the strict default of the
"before" build and the auto-transaction default of the "after" build accept). A literal that the task text quotes is written into the script
through @@n@@ (the n-th double-quoted piece of the task text).
"""
import re

import pyapi_arms as A

REL_HEAD = {
    "sqlite3": 'import sqlite3\n\n\ndef connect():\n    return sqlite3.connect("memory.db")\n\n\ncon = connect()\n',
    "duckdb": 'import duckdb\n\n\ndef connect():\n    return duckdb.connect("memory.duckdb")\n\n\ncon = connect()\n',
}
REL_FOOT = {"sqlite3": "\ncon.commit()\ncon.close()\n", "duckdb": "\ncon.close()\n"}
REL_PRE = '''

def one(sql, *params):
    return con.execute(sql, params).fetchone()[0]


def rows(sql, *params):
    return con.execute(sql, params).fetchall()


def next_id(table):
    return one(f"SELECT COALESCE(MAX(id), 0) + 1 FROM {table}")


def add_memory(content, kind, importance, created, topics=(), persons=()):
    mid = next_id("Memory")
    con.execute("INSERT INTO Memory (id, content, kind, importance, created) VALUES (?, ?, ?, ?, ?)", (mid, content, kind, importance, created))
    for t in topics:
        con.execute("INSERT INTO ABOUT (source_id, target_id) VALUES (?, (SELECT id FROM Topic WHERE name = ?))", (mid, t))
    for p in persons:
        con.execute("INSERT INTO MENTIONS (source_id, target_id) VALUES (?, (SELECT id FROM Person WHERE name = ?))", (mid, p))
    return mid


def delete_memories(ids):
    for i in ids:
        con.execute("DELETE FROM MENTIONS WHERE source_id = ?", (i,))
        con.execute("DELETE FROM ABOUT WHERE source_id = ?", (i,))
        con.execute("DELETE FROM Memory WHERE id = ?", (i,))


'''
REL = {
    "R1": 'add_memory("Carol booked the Osaka flights", "event", 4, "2026-07-01", ["travel"], ["Carol"])',
    "R2": ('add_memory("Lena prefers window seats", "preference", 3, "2026-07-02", ["travel"], ["Lena"])\n'
           'add_memory("Renew the gym membership", "plan", 5, "2026-07-03", ["health"], [])'),
    "R3": ('add_memory("Bob and Eve discussed the Lisbon conference", "event", 2, "2026-07-04", ["work"], ["Bob", "Eve"])\n'
           'mid = one("SELECT id FROM Memory WHERE content = ?", "Bob and Eve discussed the Lisbon conference")\n'
           'con.execute("UPDATE Memory SET importance = 4 WHERE id = ?", (mid,))\n'
           'con.execute("INSERT INTO ABOUT (source_id, target_id) VALUES (?, (SELECT id FROM Topic WHERE name = \'travel\'))", (mid,))'),
    "R4": ('con.execute("INSERT INTO Person (id, name, role) VALUES (?, ?, ?)", (next_id("Person"), "Mira", "friend"))\n'
           'add_memory("Mira lives next to the old harbour", "note", 2, "2026-07-05", ["home"], ["Mira"])'),
    "R5": ('con.execute("INSERT INTO Topic (id, name) VALUES (?, ?)", (next_id("Topic"), "gardening"))\n'
           'add_memory("Plant the tomatoes in May", "plan", 3, "2026-07-06", ["gardening"], [])\n'
           'add_memory("Buy compost in April", "plan", 2, "2026-07-07", ["gardening"], [])\n'
           'print("ANSWER:", one("SELECT count(*) FROM ABOUT WHERE target_id = (SELECT id FROM Topic WHERE name = \'gardening\')"))'),
    "R6": ('for name in ["travel", "cooking", "pets"]:\n'
           '    if not rows("SELECT id FROM Topic WHERE name = ?", name):\n'
           '        con.execute("INSERT INTO Topic (id, name) VALUES (?, ?)", (next_id("Topic"), name))'),
    "Q1": ('ids = [r[0] for r in rows("SELECT m.id FROM Memory m JOIN ABOUT a ON a.source_id = m.id JOIN Topic t ON t.id = a.target_id "\n'
           '                        "WHERE t.name = \'travel\' ORDER BY m.created DESC LIMIT 3")]\n'
           'print("ANSWER:", ", ".join(str(i) for i in ids))'),
    "Q2": ('ids = [r[0] for r in rows("SELECT DISTINCT m.id FROM Memory m JOIN MENTIONS x ON x.source_id = m.id JOIN Person p ON p.id = x.target_id "\n'
           '                        "WHERE p.name = \'Bob\' AND m.importance >= 4 ORDER BY m.id")]\n'
           'print("ANSWER:", ", ".join(str(i) for i in ids))'),
    "Q3": ('names = [r[0] for r in rows("SELECT DISTINCT t.name FROM Topic t JOIN ABOUT a ON a.target_id = t.id JOIN MENTIONS x ON x.source_id = a.source_id "\n'
           '                           "JOIN Person p ON p.id = x.target_id WHERE p.name = \'Alice\' ORDER BY t.name")]\n'
           'print("ANSWER:", ", ".join(names))'),
    "Q4": ('cities = [r[0] for r in rows("SELECT f.detail FROM Fact f JOIN DESCRIBES d ON d.source_id = f.id JOIN Person p ON p.id = d.target_id "\n'
           '                            "WHERE p.name = \'Dana\' AND f.attribute = \'city\' ORDER BY f.valid_from")]\n'
           'print("ANSWER:", cities[-1])\nprint("ANSWER:", cities[-2])'),
    "Q5": ('avg = one("SELECT AVG(m.importance) FROM Memory m JOIN ABOUT a ON a.source_id = m.id JOIN Topic t ON t.id = a.target_id WHERE t.name = \'food\'")\n'
           'print(f"ANSWER: {avg:.2f}")'),
    "Q6": 'print("ANSWER:", one("SELECT count(*) FROM Memory WHERE created >= \'2026-03-01\' AND created < \'2026-04-01\' AND importance >= 4"))',
    "C1": 'con.execute("UPDATE Memory SET importance = 5 WHERE content = ?", (@@0@@,))',
    "C2": 'con.execute("UPDATE Memory SET content = content || \' by Friday\' WHERE content = ?", (@@1@@,))',
    "C3": ('fid = one("SELECT f.id FROM Fact f JOIN DESCRIBES d ON d.source_id = f.id JOIN Person p ON p.id = d.target_id "\n'
           '          "WHERE p.name = \'Dana\' AND f.attribute = \'city\' AND f.valid_to IS NULL")\n'
           'con.execute("UPDATE Fact SET valid_to = \'2026-07-31\' WHERE id = ?", (fid,))\n'
           'new = next_id("Fact")\n'
           'con.execute("INSERT INTO Fact (id, attribute, detail, valid_from, valid_to) VALUES (?, \'city\', \'Groningen\', \'2026-08-01\', NULL)", (new,))\n'
           'con.execute("INSERT INTO DESCRIBES (source_id, target_id) VALUES (?, (SELECT id FROM Person WHERE name = \'Dana\'))", (new,))\n'
           'con.execute("INSERT INTO SUPERSEDES (source_id, target_id) VALUES (?, ?)", (new, fid))'),
    "C4": ('con.execute("UPDATE Fact SET detail = \'Initech\' WHERE attribute = \'employer\' AND valid_to IS NULL AND id IN "\n'
           '            "(SELECT source_id FROM DESCRIBES WHERE target_id = (SELECT id FROM Person WHERE name = \'Eve\'))")\n'
           'print("ANSWER:", one("SELECT f.detail FROM Fact f JOIN DESCRIBES d ON d.source_id = f.id JOIN Person p ON p.id = d.target_id "\n'
           '                     "WHERE p.name = \'Eve\' AND f.attribute = \'employer\' AND f.valid_to IS NULL"))'),
    "C5": ('mid = one("SELECT id FROM Memory WHERE content = ?", @@0@@)\n'
           'con.execute("DELETE FROM ABOUT WHERE source_id = ? AND target_id = (SELECT id FROM Topic WHERE name = \'home\')", (mid,))\n'
           'con.execute("INSERT INTO ABOUT (source_id, target_id) VALUES (?, (SELECT id FROM Topic WHERE name = \'books\'))", (mid,))'),
    "F1": 'delete_memories([one("SELECT id FROM Memory WHERE content = ?", @@0@@)])',
    "F2": ('ids = [r[0] for r in rows("SELECT m.id FROM Memory m JOIN ABOUT a ON a.source_id = m.id JOIN Topic t ON t.id = a.target_id "\n'
           '                        "WHERE t.name = \'music\' AND m.created < \'2026-03-01\'")]\n'
           'delete_memories(ids)'),
    "F3": ('pid = one("SELECT id FROM Person WHERE name = \'Frank\'")\n'
           'for (fid,) in rows("SELECT source_id FROM DESCRIBES WHERE target_id = ?", pid):\n'
           '    con.execute("DELETE FROM SUPERSEDES WHERE source_id = ? OR target_id = ?", (fid, fid))\n'
           '    con.execute("DELETE FROM DESCRIBES WHERE source_id = ?", (fid,))\n'
           '    con.execute("DELETE FROM Fact WHERE id = ?", (fid,))\n'
           'con.execute("DELETE FROM MENTIONS WHERE target_id = ?", (pid,))\n'
           'con.execute("DELETE FROM Person WHERE id = ?", (pid,))'),
    "F4": ('pid = one("SELECT id FROM Person WHERE name = \'Gina\'")\n'
           'print("ANSWER:", one("SELECT count(DISTINCT source_id) FROM MENTIONS WHERE target_id = ?", pid))\n'
           'only = [r[0] for r in rows("SELECT source_id FROM MENTIONS GROUP BY source_id HAVING count(*) = 1 AND max(target_id) = ?", pid)]\n'
           'delete_memories(only)'),
    "F5": ('mid = one("SELECT id FROM Memory WHERE content = ?", @@0@@)\n'
           'con.execute("DELETE FROM MENTIONS WHERE source_id = ? AND target_id = (SELECT id FROM Person WHERE name = \'Henry\')", (mid,))'),
    "K1": ('dups = [r[0] for r in rows("SELECT id FROM (SELECT id, ROW_NUMBER() OVER (PARTITION BY content ORDER BY created, id) AS rn FROM Memory) t WHERE rn > 1")]\n'
           'delete_memories(dups)'),
    "K2": ('counts = {m: one("SELECT count(*) FROM Memory WHERE created LIKE ?", m + "%") for m in ("2026-01", "2026-02", "2026-03")}\n'
           'for m, last in (("2026-01", "2026-01-31"), ("2026-02", "2026-02-28"), ("2026-03", "2026-03-31")):\n'
           '    add_memory(f"Summary {m}: {counts[m]} memories", "summary", 3, last)'),
    "K3": ('con.execute("INSERT INTO ABOUT (source_id, target_id) SELECT a.source_id, w.id FROM ABOUT a, Topic j, Topic w WHERE j.name = \'job\' AND w.name = \'work\' "\n'
           '            "AND a.target_id = j.id AND NOT EXISTS (SELECT 1 FROM ABOUT b WHERE b.source_id = a.source_id AND b.target_id = w.id)")\n'
           'con.execute("DELETE FROM ABOUT WHERE target_id = (SELECT id FROM Topic WHERE name = \'job\')")\n'
           'con.execute("DELETE FROM Topic WHERE name = \'job\'")'),
    "K4": ('print("ANSWER:", one("SELECT count(*) FROM Memory WHERE kind = \'note\' AND importance = 1"))\n'
           'delete_memories([r[0] for r in rows("SELECT id FROM Memory WHERE kind = \'note\' AND importance = 1 AND created < \'2026-04-01\'")])'),
    "H1": ('names = [r[0] for r in rows("SELECT DISTINCT p.name FROM Memory m JOIN ABOUT a ON a.source_id = m.id JOIN Topic t ON t.id = a.target_id "\n'
           '                           "JOIN MENTIONS x ON x.source_id = m.id JOIN Person p ON p.id = x.target_id "\n'
           '                           "WHERE t.name = \'travel\' AND m.created > \'2026-04-01\' ORDER BY p.name")]\n'
           'print("ANSWER:", ", ".join(names))'),
    "H2": ('names = [r[0] for r in rows("SELECT t.name FROM Topic t WHERE EXISTS (SELECT 1 FROM ABOUT a JOIN MENTIONS x ON x.source_id = a.source_id JOIN Person p ON p.id = x.target_id "\n'
           '                           "WHERE a.target_id = t.id AND p.name = ?) AND EXISTS (SELECT 1 FROM ABOUT a JOIN MENTIONS x ON x.source_id = a.source_id "\n'
           '                           "JOIN Person p ON p.id = x.target_id WHERE a.target_id = t.id AND p.name = ?) ORDER BY t.name", "@@A@@", "@@B@@")]\n'
           'print("ANSWER:", ", ".join(names))'),
    "H3": ('print("ANSWER:", one("SELECT f.detail FROM Fact f JOIN DESCRIBES d ON d.source_id = f.id JOIN Person p ON p.id = d.target_id "\n'
           '                     "WHERE p.name = \'Dana\' AND f.attribute = \'city\' ORDER BY f.valid_from LIMIT 1"))'),
    "H4": ('con.execute("INSERT INTO MENTIONS (source_id, target_id) SELECT m.id, p.id FROM Memory m JOIN ABOUT a ON a.source_id = m.id JOIN Topic t ON t.id = a.target_id, Person p "\n'
           '            "WHERE t.name = \'travel\' AND m.content LIKE \'%Lisbon%\' AND p.name = \'Ivan\' "\n'
           '            "AND NOT EXISTS (SELECT 1 FROM MENTIONS x WHERE x.source_id = m.id AND x.target_id = p.id)")'),
    "S1": ('con.execute("CREATE TABLE IF NOT EXISTS Topic (id INTEGER PRIMARY KEY, name TEXT)")\n'
           'con.execute("INSERT INTO Topic (id, name) SELECT 1, \'inbox\' WHERE NOT EXISTS (SELECT 1 FROM Topic WHERE id = 1)")'),
    "S2": ('con.execute("CREATE TABLE Person (id INTEGER PRIMARY KEY, name TEXT, role TEXT)")\n'
           'con.execute("CREATE TABLE Memory (id INTEGER PRIMARY KEY, content TEXT, kind TEXT, importance INTEGER, created TEXT)")\n'
           'con.execute("CREATE TABLE MENTIONS (source_id INTEGER, target_id INTEGER)")'),
    "S3": ('import json\n\ndata = json.load(open("seed.json"))\n'
           'for table in ("Person", "Topic", "Memory", "Fact"):\n'
           '    for row in data[table]:\n'
           '        con.execute(f"INSERT INTO {table} VALUES ({\', \'.join(\'?\' * len(row))})", row)\n'
           'for table in ("MENTIONS", "ABOUT", "DESCRIBES", "SUPERSEDES"):\n'
           '    for source, target in data[table]:\n'
           '        con.execute(f"INSERT INTO {table} (source_id, target_id) VALUES (?, ?)", (source, target))'),
    "S4": ('add_memory("Ivan plans the jazz festival", "event", 3, "2026-07-10", ["music"], ["Ivan"])\n'
           'con.commit()\n'
           'con.close()\ncon = connect()\n'
           'print("ANSWER:", one("SELECT count(*) FROM Memory WHERE kind = \'event\'"))'),
}

LBUG_HEAD = 'import ladybug\n\ndb = ladybug.Database("memory.lbug")\nconn = ladybug.Connection(db)\n'
LBUG_FOOT = "\nconn.close()\ndb.close()\n"
LBUG_PRE = '''

def rows(query, **params):
    return conn.execute(query, params).get_all()


def one(query, **params):
    return rows(query, **params)[0][0]


def next_id(label):
    return one(f"MATCH (n:{label}) RETURN coalesce(max(n.id), 0) + 1")


def add_memory(content, kind, importance, created, topics=(), persons=()):
    mid = next_id("Memory")
    conn.execute("CREATE (:Memory {id: $id, content: $c, kind: $k, importance: $i, created: $d})", {"id": mid, "c": content, "k": kind, "i": importance, "d": created})
    for t in topics:
        conn.execute("MATCH (m:Memory {id: $m}), (t:Topic {name: $t}) CREATE (m)-[:ABOUT]->(t)", {"m": mid, "t": t})
    for p in persons:
        conn.execute("MATCH (m:Memory {id: $m}), (p:Person {name: $p}) CREATE (m)-[:MENTIONS]->(p)", {"m": mid, "p": p})
    return mid


def delete_memories(ids):
    for i in ids:
        conn.execute("MATCH (m:Memory {id: $id}) DETACH DELETE m", {"id": i})


def city_chain(person):
    return [r[0] for r in rows("MATCH (f:Fact {attribute: 'city'})-[:DESCRIBES]->(p:Person {name: $p}) RETURN f.detail ORDER BY f.valid_from", p=person)]


'''
LBUG = {
    "R1": REL["R1"], "R2": REL["R2"],
    "R3": ('add_memory("Bob and Eve discussed the Lisbon conference", "event", 2, "2026-07-04", ["work"], ["Bob", "Eve"])\n'
           'conn.execute("MATCH (m:Memory {content: $c}), (t:Topic {name: \'travel\'}) SET m.importance = 4 CREATE (m)-[:ABOUT]->(t)", {"c": "Bob and Eve discussed the Lisbon conference"})'),
    "R4": ('conn.execute("CREATE (:Person {id: $id, name: \'Mira\', role: \'friend\'})", {"id": next_id("Person")})\n'
           'add_memory("Mira lives next to the old harbour", "note", 2, "2026-07-05", ["home"], ["Mira"])'),
    "R5": ('conn.execute("CREATE (:Topic {id: $id, name: \'gardening\'})", {"id": next_id("Topic")})\n'
           'add_memory("Plant the tomatoes in May", "plan", 3, "2026-07-06", ["gardening"], [])\n'
           'add_memory("Buy compost in April", "plan", 2, "2026-07-07", ["gardening"], [])\n'
           'print("ANSWER:", one("MATCH (m:Memory)-[:ABOUT]->(t:Topic {name: \'gardening\'}) RETURN count(DISTINCT m)"))'),
    "R6": ('for name in ["travel", "cooking", "pets"]:\n'
           '    if not rows("MATCH (t:Topic {name: $n}) RETURN t.id", n=name):\n'
           '        conn.execute("CREATE (:Topic {id: $id, name: $n})", {"id": next_id("Topic"), "n": name})'),
    "Q1": ('ids = [r[0] for r in rows("MATCH (m:Memory)-[:ABOUT]->(t:Topic {name: \'travel\'}) RETURN m.id ORDER BY m.created DESC LIMIT 3")]\n'
           'print("ANSWER:", ", ".join(str(i) for i in ids))'),
    "Q2": ('ids = [r[0] for r in rows("MATCH (m:Memory)-[:MENTIONS]->(p:Person {name: \'Bob\'}) WHERE m.importance >= 4 RETURN DISTINCT m.id ORDER BY m.id")]\n'
           'print("ANSWER:", ", ".join(str(i) for i in ids))'),
    "Q3": ('names = [r[0] for r in rows("MATCH (t:Topic)<-[:ABOUT]-(m:Memory)-[:MENTIONS]->(p:Person {name: \'Alice\'}) RETURN DISTINCT t.name ORDER BY t.name")]\n'
           'print("ANSWER:", ", ".join(names))'),
    "Q4": 'cities = city_chain("Dana")\nprint("ANSWER:", cities[-1])\nprint("ANSWER:", cities[-2])',
    "Q5": ('avg = one("MATCH (m:Memory)-[:ABOUT]->(t:Topic {name: \'food\'}) RETURN avg(m.importance)")\n'
           'print(f"ANSWER: {avg:.2f}")'),
    "Q6": 'print("ANSWER:", one("MATCH (m:Memory) WHERE m.created >= \'2026-03-01\' AND m.created < \'2026-04-01\' AND m.importance >= 4 RETURN count(*)"))',
    "C1": 'conn.execute("MATCH (m:Memory {content: $c}) SET m.importance = 5", {"c": @@0@@})',
    "C2": 'conn.execute("MATCH (m:Memory {content: $c}) SET m.content = $c + \' by Friday\'", {"c": @@1@@})',
    "C3": ('fid = one("MATCH (f:Fact {attribute: \'city\'})-[:DESCRIBES]->(p:Person {name: \'Dana\'}) WHERE f.valid_to IS NULL RETURN f.id")\n'
           'conn.execute("MATCH (f:Fact {id: $id}) SET f.valid_to = \'2026-07-31\'", {"id": fid})\n'
           'new = next_id("Fact")\n'
           'conn.execute("CREATE (:Fact {id: $id, attribute: \'city\', detail: \'Groningen\', valid_from: \'2026-08-01\'})", {"id": new})\n'
           'conn.execute("MATCH (f:Fact {id: $f}), (p:Person {name: \'Dana\'}) CREATE (f)-[:DESCRIBES]->(p)", {"f": new})\n'
           'conn.execute("MATCH (n:Fact {id: $n}), (o:Fact {id: $o}) CREATE (n)-[:SUPERSEDES]->(o)", {"n": new, "o": fid})'),
    "C4": ('conn.execute("MATCH (f:Fact {attribute: \'employer\'})-[:DESCRIBES]->(p:Person {name: \'Eve\'}) WHERE f.valid_to IS NULL SET f.detail = \'Initech\'")\n'
           'print("ANSWER:", one("MATCH (f:Fact {attribute: \'employer\'})-[:DESCRIBES]->(p:Person {name: \'Eve\'}) WHERE f.valid_to IS NULL RETURN f.detail"))'),
    "C5": ('mid = one("MATCH (m:Memory {content: $c}) RETURN m.id", c=@@0@@)\n'
           'conn.execute("MATCH (m:Memory {id: $m})-[r:ABOUT]->(t:Topic {name: \'home\'}) DELETE r", {"m": mid})\n'
           'conn.execute("MATCH (m:Memory {id: $m}), (t:Topic {name: \'books\'}) CREATE (m)-[:ABOUT]->(t)", {"m": mid})'),
    "F1": 'delete_memories([one("MATCH (m:Memory {content: $c}) RETURN m.id", c=@@0@@)])',
    "F2": ('ids = [r[0] for r in rows("MATCH (m:Memory)-[:ABOUT]->(t:Topic {name: \'music\'}) WHERE m.created < \'2026-03-01\' RETURN DISTINCT m.id")]\n'
           'delete_memories(ids)'),
    "F3": ('conn.execute("MATCH (f:Fact)-[:DESCRIBES]->(p:Person {name: \'Frank\'}) DETACH DELETE f")\n'
           'conn.execute("MATCH (p:Person {name: \'Frank\'}) DETACH DELETE p")'),
    "F4": ('print("ANSWER:", one("MATCH (m:Memory)-[:MENTIONS]->(p:Person {name: \'Gina\'}) RETURN count(DISTINCT m)"))\n'
           'only = [r[0] for r in rows("MATCH (m:Memory)-[:MENTIONS]->(p:Person) WITH m, count(p) AS n, collect(p.name) AS names WHERE n = 1 AND names[1] = \'Gina\' RETURN m.id")]\n'
           'delete_memories(only)'),
    "F5": ('conn.execute("MATCH (m:Memory {content: $c})-[r:MENTIONS]->(p:Person {name: \'Henry\'}) DELETE r", {"c": @@0@@})'),
    "K1": ('seen, dups = set(), []\n'
           'for mid, content in rows("MATCH (m:Memory) RETURN m.id, m.content ORDER BY m.created, m.id"):\n'
           '    if content in seen:\n        dups.append(mid)\n    seen.add(content)\n'
           'delete_memories(dups)'),
    "K2": ('counts = {m: one("MATCH (x:Memory) WHERE x.created STARTS WITH $m RETURN count(*)", m=m) for m in ("2026-01", "2026-02", "2026-03")}\n'
           'for m, last in (("2026-01", "2026-01-31"), ("2026-02", "2026-02-28"), ("2026-03", "2026-03-31")):\n'
           '    add_memory(f"Summary {m}: {counts[m]} memories", "summary", 3, last)'),
    "K3": ('conn.execute("MATCH (m:Memory)-[:ABOUT]->(j:Topic {name: \'job\'}), (w:Topic {name: \'work\'}) WHERE NOT EXISTS { MATCH (m)-[:ABOUT]->(w) } CREATE (m)-[:ABOUT]->(w)")\n'
           'conn.execute("MATCH (j:Topic {name: \'job\'}) DETACH DELETE j")'),
    "K4": ('print("ANSWER:", one("MATCH (m:Memory) WHERE m.kind = \'note\' AND m.importance = 1 RETURN count(*)"))\n'
           'delete_memories([r[0] for r in rows("MATCH (m:Memory) WHERE m.kind = \'note\' AND m.importance = 1 AND m.created < \'2026-04-01\' RETURN m.id")])'),
    "H1": ('names = [r[0] for r in rows("MATCH (t:Topic {name: \'travel\'})<-[:ABOUT]-(m:Memory)-[:MENTIONS]->(p:Person) WHERE m.created > \'2026-04-01\' RETURN DISTINCT p.name ORDER BY p.name")]\n'
           'print("ANSWER:", ", ".join(names))'),
    "H2": ('names = [r[0] for r in rows("MATCH (t:Topic)<-[:ABOUT]-(m1:Memory)-[:MENTIONS]->(a:Person {name: $a}), (t)<-[:ABOUT]-(m2:Memory)-[:MENTIONS]->(b:Person {name: $b}) RETURN DISTINCT t.name ORDER BY t.name", a="@@A@@", b="@@B@@")]\n'
           'print("ANSWER:", ", ".join(names))'),
    "H3": 'print("ANSWER:", city_chain("Dana")[0])',
    "H4": ('conn.execute("MATCH (m:Memory)-[:ABOUT]->(t:Topic {name: \'travel\'}), (p:Person {name: \'Ivan\'}) WHERE m.content CONTAINS \'Lisbon\' AND NOT EXISTS { MATCH (m)-[:MENTIONS]->(p) } CREATE (m)-[:MENTIONS]->(p)")'),
    "S1": ('for stmt in ["CREATE NODE TABLE IF NOT EXISTS Topic(id INT64, name STRING, PRIMARY KEY (id))"]:\n    conn.execute(stmt)\n'
           'if not rows("MATCH (t:Topic {id: 1}) RETURN t.id"):\n    conn.execute("CREATE (:Topic {id: 1, name: \'inbox\'})")'),
    "S2": ('conn.execute("CREATE NODE TABLE Person(id INT64, name STRING, role STRING, PRIMARY KEY (id))")\n'
           'conn.execute("CREATE NODE TABLE Memory(id INT64, content STRING, kind STRING, importance INT64, created STRING, PRIMARY KEY (id))")\n'
           'conn.execute("CREATE REL TABLE MENTIONS(FROM Memory TO Person)")'),
    "S3": ('import json\n\ndata = json.load(open("seed.json"))\n'
           'cols = {"Person": ["id", "name", "role"], "Topic": ["id", "name"], "Memory": ["id", "content", "kind", "importance", "created"],\n'
           '        "Fact": ["id", "attribute", "detail", "valid_from", "valid_to"]}\n'
           'for table, names in cols.items():\n'
           '    for row in data[table]:\n'
           '        props = {n: v for n, v in zip(names, row) if v is not None}\n'
           '        conn.execute(f"CREATE (:{table} {{" + ", ".join(f"{n}: ${n}" for n in props) + "})", props)\n'
           'ends = {"MENTIONS": ("Memory", "Person"), "ABOUT": ("Memory", "Topic"), "DESCRIBES": ("Fact", "Person"), "SUPERSEDES": ("Fact", "Fact")}\n'
           'for rel, (src, dst) in ends.items():\n'
           '    for a, b in data[rel]:\n'
           '        conn.execute(f"MATCH (x:{src} {{id: $a}}), (y:{dst} {{id: $b}}) CREATE (x)-[:{rel}]->(y)", {"a": a, "b": b})'),
    "S4": ('add_memory("Ivan plans the jazz festival", "event", 3, "2026-07-10", ["music"], ["Ivan"])\n'
           'conn.close()\ndb.close()\n'
           'db = ladybug.Database("memory.lbug")\nconn = ladybug.Connection(db)\n'
           'print("ANSWER:", one("MATCH (m:Memory) WHERE m.kind = \'event\' RETURN count(*)"))'),
}

ADB_HEAD = 'import arcadedb\n\ndb = arcadedb.open_database("memory")\n'
ADB_FOOT = "\ndb.close()\n"
ADB_PRE = '''

def one(sql, *params):
    return db.query("sql", sql, *params).first()


def rows(sql, *params):
    return db.query("sql", sql, *params).to_list()


def next_id(vertex_type):
    return (one(f"SELECT max(id) AS m FROM {vertex_type}").get("m") or 0) + 1


def add_memory(content, kind, importance, created, topics=(), persons=()):
    mid = next_id("Memory")
    db.command("sql", "CREATE VERTEX Memory SET id = ?, content = ?, kind = ?, importance = ?, created = ?", mid, content, kind, importance, created)
    for t in topics:
        db.command("sql", "CREATE EDGE ABOUT FROM (SELECT FROM Memory WHERE id = ?) TO (SELECT FROM Topic WHERE name = ?)", mid, t)
    for p in persons:
        db.command("sql", "CREATE EDGE MENTIONS FROM (SELECT FROM Memory WHERE id = ?) TO (SELECT FROM Person WHERE name = ?)", mid, p)
    return mid


def delete_memories(ids):
    for i in ids:
        db.command("sql", "DELETE FROM Memory WHERE id = ?", i)


'''
# the body of an arcadedb script runs inside one transaction; the keys listed in ADB_BARE run without (schema statements, close and reopen)
ADB_BARE = {"S1", "S2", "S4"}
ADB = {
    "R1": REL["R1"], "R2": REL["R2"],
    "R3": ('add_memory("Bob and Eve discussed the Lisbon conference", "event", 2, "2026-07-04", ["work"], ["Bob", "Eve"])\n'
           'db.command("sql", "UPDATE Memory SET importance = 4 WHERE content = ?", "Bob and Eve discussed the Lisbon conference")\n'
           'db.command("sql", "CREATE EDGE ABOUT FROM (SELECT FROM Memory WHERE content = ?) TO (SELECT FROM Topic WHERE name = \'travel\')", "Bob and Eve discussed the Lisbon conference")'),
    "R4": ('db.command("sql", "CREATE VERTEX Person SET id = ?, name = \'Mira\', role = \'friend\'", next_id("Person"))\n'
           'add_memory("Mira lives next to the old harbour", "note", 2, "2026-07-05", ["home"], ["Mira"])'),
    "R5": ('db.command("sql", "CREATE VERTEX Topic SET id = ?, name = \'gardening\'", next_id("Topic"))\n'
           'add_memory("Plant the tomatoes in May", "plan", 3, "2026-07-06", ["gardening"], [])\n'
           'add_memory("Buy compost in April", "plan", 2, "2026-07-07", ["gardening"], [])\n'
           'print("ANSWER:", one("SELECT count(*) AS n FROM Memory WHERE out(\'ABOUT\').name CONTAINS \'gardening\'").get("n"))'),
    "R6": ('for name in ["travel", "cooking", "pets"]:\n'
           '    if not rows("SELECT FROM Topic WHERE name = ?", name):\n'
           '        db.command("sql", "CREATE VERTEX Topic SET id = ?, name = ?", next_id("Topic"), name)'),
    "Q1": ('ids = [r["id"] for r in rows("SELECT id FROM Memory WHERE out(\'ABOUT\').name CONTAINS \'travel\' ORDER BY created DESC LIMIT 3")]\n'
           'print("ANSWER:", ", ".join(str(i) for i in ids))'),
    "Q2": ('ids = [r["id"] for r in rows("SELECT id FROM Memory WHERE out(\'MENTIONS\').name CONTAINS \'Bob\' AND importance >= 4 ORDER BY id")]\n'
           'print("ANSWER:", ", ".join(str(i) for i in ids))'),
    "Q3": ('names = set()\n'
           'for r in rows("SELECT out(\'ABOUT\').name AS topics FROM Memory WHERE out(\'MENTIONS\').name CONTAINS \'Alice\'"):\n'
           '    names.update(r["topics"])\n'
           'print("ANSWER:", ", ".join(sorted(names)))'),
    "Q4": ('cities = [r["detail"] for r in rows("SELECT detail, valid_from FROM Fact WHERE attribute = \'city\' AND out(\'DESCRIBES\').name CONTAINS \'Dana\' ORDER BY valid_from")]\n'
           'print("ANSWER:", cities[-1])\nprint("ANSWER:", cities[-2])'),
    "Q5": ('avg = one("SELECT avg(importance) AS a FROM Memory WHERE out(\'ABOUT\').name CONTAINS \'food\'").get("a")\n'
           'print(f"ANSWER: {avg:.2f}")'),
    "Q6": 'print("ANSWER:", one("SELECT count(*) AS n FROM Memory WHERE created >= \'2026-03-01\' AND created < \'2026-04-01\' AND importance >= 4").get("n"))',
    "C1": 'db.command("sql", "UPDATE Memory SET importance = 5 WHERE content = ?", @@0@@)',
    "C2": 'db.command("sql", "UPDATE Memory SET content = ? WHERE content = ?", @@1@@ + " by Friday", @@1@@)',
    "C3": ('fid = one("SELECT id FROM Fact WHERE attribute = \'city\' AND valid_to IS NULL AND out(\'DESCRIBES\').name CONTAINS \'Dana\'").get("id")\n'
           'db.command("sql", "UPDATE Fact SET valid_to = \'2026-07-31\' WHERE id = ?", fid)\n'
           'new = (one("SELECT max(id) AS m FROM Fact").get("m") or 0) + 1\n'
           'db.command("sql", "CREATE VERTEX Fact SET id = ?, attribute = \'city\', detail = \'Groningen\', valid_from = \'2026-08-01\'", new)\n'
           'db.command("sql", "CREATE EDGE DESCRIBES FROM (SELECT FROM Fact WHERE id = ?) TO (SELECT FROM Person WHERE name = \'Dana\')", new)\n'
           'db.command("sql", "CREATE EDGE SUPERSEDES FROM (SELECT FROM Fact WHERE id = ?) TO (SELECT FROM Fact WHERE id = ?)", new, fid)'),
    "C4": ('db.command("sql", "UPDATE Fact SET detail = \'Initech\' WHERE attribute = \'employer\' AND valid_to IS NULL AND out(\'DESCRIBES\').name CONTAINS \'Eve\'")\n'
           'print("ANSWER:", one("SELECT detail FROM Fact WHERE attribute = \'employer\' AND valid_to IS NULL AND out(\'DESCRIBES\').name CONTAINS \'Eve\'").get("detail"))'),
    "C5": ('db.command("sql", "DELETE FROM ABOUT WHERE out.content = ? AND in.name = \'home\'", @@0@@)\n'
           'db.command("sql", "CREATE EDGE ABOUT FROM (SELECT FROM Memory WHERE content = ?) TO (SELECT FROM Topic WHERE name = \'books\')", @@0@@)'),
    "F1": 'db.command("sql", "DELETE FROM Memory WHERE content = ?", @@0@@)',
    "F2": 'db.command("sql", "DELETE FROM Memory WHERE out(\'ABOUT\').name CONTAINS \'music\' AND created < \'2026-03-01\'")',
    "F3": ('db.command("sql", "DELETE FROM Fact WHERE out(\'DESCRIBES\').name CONTAINS \'Frank\'")\n'
           'db.command("sql", "DELETE FROM Person WHERE name = \'Frank\'")'),
    "F4": ('print("ANSWER:", one("SELECT count(*) AS n FROM Memory WHERE out(\'MENTIONS\').name CONTAINS \'Gina\'").get("n"))\n'
           'only = [r["id"] for r in rows("SELECT id, out(\'MENTIONS\').name AS who FROM Memory WHERE out(\'MENTIONS\').name CONTAINS \'Gina\'") if r["who"] == ["Gina"]]\n'
           'delete_memories(only)'),
    "F5": 'db.command("sql", "DELETE FROM MENTIONS WHERE out.content = ? AND in.name = \'Henry\'", @@0@@)',
    "K1": ('seen, dups = set(), []\n'
           'for r in rows("SELECT id, content FROM Memory ORDER BY created, id"):\n'
           '    if r["content"] in seen:\n        dups.append(r["id"])\n    seen.add(r["content"])\n'
           'delete_memories(dups)'),
    "K2": ('counts = {m: one("SELECT count(*) AS n FROM Memory WHERE created LIKE ?", m + "%").get("n") for m in ("2026-01", "2026-02", "2026-03")}\n'
           'for m, last in (("2026-01", "2026-01-31"), ("2026-02", "2026-02-28"), ("2026-03", "2026-03-31")):\n'
           '    add_memory(f"Summary {m}: {counts[m]} memories", "summary", 3, last)'),
    "K3": ('for r in rows("SELECT id FROM Memory WHERE out(\'ABOUT\').name CONTAINS \'job\' AND NOT (out(\'ABOUT\').name CONTAINS \'work\')"):\n'
           '    db.command("sql", "CREATE EDGE ABOUT FROM (SELECT FROM Memory WHERE id = ?) TO (SELECT FROM Topic WHERE name = \'work\')", r["id"])\n'
           'db.command("sql", "DELETE FROM Topic WHERE name = \'job\'")'),
    "K4": ('print("ANSWER:", one("SELECT count(*) AS n FROM Memory WHERE kind = \'note\' AND importance = 1").get("n"))\n'
           'db.command("sql", "DELETE FROM Memory WHERE kind = \'note\' AND importance = 1 AND created < \'2026-04-01\'")'),
    "H1": ('names = set()\n'
           'for r in rows("SELECT out(\'MENTIONS\').name AS who FROM Memory WHERE out(\'ABOUT\').name CONTAINS \'travel\' AND created > \'2026-04-01\'"):\n'
           '    names.update(r["who"])\n'
           'print("ANSWER:", ", ".join(sorted(names)))'),
    "H2": ('topics = {}\n'
           'for r in rows("SELECT out(\'ABOUT\').name AS topics, out(\'MENTIONS\').name AS who FROM Memory"):\n'
           '    for who in r["who"]:\n'
           '        topics.setdefault(who, set()).update(r["topics"])\n'
           'print("ANSWER:", ", ".join(sorted(topics["@@A@@"] & topics["@@B@@"])))'),
    "H3": ('print("ANSWER:", one("SELECT detail FROM Fact WHERE attribute = \'city\' AND out(\'DESCRIBES\').name CONTAINS \'Dana\' ORDER BY valid_from LIMIT 1").get("detail"))'),
    "H4": ('for r in rows("SELECT id FROM Memory WHERE out(\'ABOUT\').name CONTAINS \'travel\' AND content LIKE \'%Lisbon%\' AND NOT (out(\'MENTIONS\').name CONTAINS \'Ivan\')"):\n'
           '    db.command("sql", "CREATE EDGE MENTIONS FROM (SELECT FROM Memory WHERE id = ?) TO (SELECT FROM Person WHERE name = \'Ivan\')", r["id"])'),
    "S2": ('db.command("sql", "CREATE VERTEX TYPE Person")\ndb.command("sql", "CREATE PROPERTY Person.id LONG")\ndb.command("sql", "CREATE PROPERTY Person.name STRING")\n'
           'db.command("sql", "CREATE PROPERTY Person.role STRING")\ndb.command("sql", "CREATE INDEX ON Person (id) UNIQUE")\n'
           'db.command("sql", "CREATE VERTEX TYPE Memory")\ndb.command("sql", "CREATE PROPERTY Memory.id LONG")\ndb.command("sql", "CREATE PROPERTY Memory.content STRING")\n'
           'db.command("sql", "CREATE PROPERTY Memory.kind STRING")\ndb.command("sql", "CREATE PROPERTY Memory.importance INTEGER")\n'
           'db.command("sql", "CREATE PROPERTY Memory.created STRING")\ndb.command("sql", "CREATE INDEX ON Memory (id) UNIQUE")\n'
           'db.command("sql", "CREATE EDGE TYPE MENTIONS")'),
    "S3": ('import json\n\ndata = json.load(open("seed.json"))\n'
           'cols = {"Person": ["id", "name", "role"], "Topic": ["id", "name"], "Memory": ["id", "content", "kind", "importance", "created"],\n'
           '        "Fact": ["id", "attribute", "detail", "valid_from", "valid_to"]}\n'
           'for table, names in cols.items():\n'
           '    for row in data[table]:\n'
           '        props = [(n, v) for n, v in zip(names, row) if v is not None]\n'
           '        db.command("sql", f"CREATE VERTEX {table} SET " + ", ".join(f"{n} = ?" for n, _ in props), *[v for _, v in props])\n'
           'ends = {"MENTIONS": ("Memory", "Person"), "ABOUT": ("Memory", "Topic"), "DESCRIBES": ("Fact", "Person"), "SUPERSEDES": ("Fact", "Fact")}\n'
           'for rel, (src, dst) in ends.items():\n'
           '    for a, b in data[rel]:\n'
           '        db.command("sql", f"CREATE EDGE {rel} FROM (SELECT FROM {src} WHERE id = ?) TO (SELECT FROM {dst} WHERE id = ?)", a, b)'),
    "S4": ('with db.transaction():\n'
           '    add_memory("Ivan plans the jazz festival", "event", 3, "2026-07-10", ["music"], ["Ivan"])\n'
           'db.close()\ndb = arcadedb.open_database("memory")\n'
           'print("ANSWER:", one("SELECT count(*) AS n FROM Memory WHERE kind = \'event\'").get("n"))'),
}
# S1 of arcadedb is a whole script (open or create by hand, then the schema and the row inside a transaction)
ADB["S1"] = ('import os\n\nimport arcadedb\n\n'
             'if os.path.exists("memory"):\n    db = arcadedb.open_database("memory")\nelse:\n    db = arcadedb.create_database("memory")\n'
             'if not db.query("sql", "SELECT FROM schema:types WHERE name = \'Topic\'").to_list():\n'
             '    db.command("sql", "CREATE VERTEX TYPE Topic")\n    db.command("sql", "CREATE PROPERTY Topic.id LONG")\n'
             '    db.command("sql", "CREATE PROPERTY Topic.name STRING")\n    db.command("sql", "CREATE INDEX ON Topic (id) UNIQUE")\n'
             'if not db.query("sql", "SELECT FROM Topic WHERE id = 1").to_list():\n'
             '    with db.transaction():\n        db.command("sql", "CREATE VERTEX Topic SET id = 1, name = \'inbox\'")\n'
             'db.close()\n')


def literals(task):
    return re.findall(r'"([^"]+)"', task["text"])


def build_ref(cell, task):
    """The complete reference script for `task` on `cell`."""
    fam = A.SPEC[cell]["family"]
    tid = task["id"]
    if fam == "rel":
        body = REL[tid]
        text = REL_HEAD[cell] + REL_PRE + body + "\n" + REL_FOOT[cell]
    elif fam == "lbug":
        text = LBUG_HEAD + LBUG_PRE + LBUG[tid] + "\n" + LBUG_FOOT
    else:
        body = ADB[tid]
        if tid == "S1":
            text = body
        elif tid in ADB_BARE:
            text = ADB_HEAD + ADB_PRE + body + "\n" + ("" if tid == "S4" else ADB_FOOT)
            if tid == "S4":
                text += ADB_FOOT
        else:
            indented = "\n".join(("    " + ln) if ln else ln for ln in body.split("\n"))
            text = ADB_HEAD + ADB_PRE + "with db.transaction():\n" + indented + "\n" + ADB_FOOT
    lits = literals(task)
    for i, lit in enumerate(lits):
        text = text.replace(f"@@{i}@@", repr(lit))
    if "@@A@@" in text:
        names = re.findall(r"mentions (\w+)", task["text"])
        text = text.replace("@@A@@", names[0]).replace("@@B@@", names[1])
    assert "@@" not in text, (cell, tid)
    return text
