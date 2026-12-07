#!/usr/bin/env python3
# REMOVE WHEN: the gremlin-writes candidates are filed or dropped.
"""min_cases.py OUT.jsonl -> hand-minimised cases for every distinct candidate pattern (tiny seeds, one write traversal)."""
import json, sys
P2 = [[1, "person", {"name": "ann", "age": 30}], [2, "person", {"name": "bob", "age": 40}]]
E1 = [[101, "knows", 1, 2, {"w": 1}]]
C = [
 ("corrupt.addE-from-removed-var", [[1, "person", {"name": "ann"}]], [], 'g.V().has("uid",1).as("x").sideEffect(__.drop()).addV("n").property("uid",50).addE("r").from("x")'),
 ("corrupt.addE-from-removed-traverser", P2, [], 'g.V().has("uid",1).sideEffect(__.drop()).addE("r").to(__.V().has("uid",2))'),
 ("corrupt.addE-to-removed", P2, [], 'g.V().has("uid",1).as("x").V().has("uid",2).as("y").sideEffect(__.drop()).select("x").addE("r").to("y")'),
 ("scan-sees-own-writes.addV-count", P2, [], 'g.V().sideEffect(__.addV("n")).count()'),
 ("scan-sees-own-writes.addV-same-label", P2, [], 'g.V().hasLabel("person").sideEffect(__.addV("person")).count()'),
 ("scan-sees-own-writes.addE", P2, E1, 'g.E().sideEffect(__.addE("e2").from(__.outV()).to(__.inV())).count()'),
 ("scan-sees-own-writes.choose", P2, [], 'g.V().choose(__.hasLabel("person"),__.addV("pc"),__.addV("tc"))'),
 ("scan-sees-own-writes.drop-then-add-same-uid", P2, [], 'g.V().has("uid",1).sideEffect(__.drop()).addV("person").property("uid",1)'),
 ("removed-read.valueMap", P2, [], 'g.V().has("uid",1).sideEffect(__.drop()).valueMap()'),
 ("removed-read.values", P2, [], 'g.V().has("uid",1).sideEffect(__.drop()).values("name")'),
 ("removed-read.has", P2, [], 'g.V().has("uid",1).sideEffect(__.drop()).has("name")'),
 ("removed-read.bothE", P2, E1, 'g.V().has("uid",1).sideEffect(__.drop()).bothE().count()'),
 ("removed-read.edge-inV", P2, E1, 'g.E().has("uid",101).sideEffect(__.drop()).inV().count()'),
 ("removed-read.prop-then-drop", P2, [], 'g.V().has("uid",1).property("k",1).sideEffect(__.drop()).values("k")'),
 ("removed-write.property", P2, [], 'g.V().has("uid",1).sideEffect(__.drop()).property("k",1)'),
 ("removed-write.edge-property", P2, E1, 'g.E().has("uid",101).sideEffect(__.drop()).property("w",2)'),
 ("removed-write.double-drop", P2, [], 'g.V().has("uid",1).sideEffect(__.drop()).sideEffect(__.drop())'),
 ("atomic.addV-fail", P2, E1, 'g.addV("z").property("uid",50).fail()'),
 ("atomic.property-fail", P2, E1, 'g.V().has("uid",1).property("age",99).fail()'),
 ("atomic.drop-fail", P2, E1, 'g.V().has("uid",1).sideEffect(__.drop()).fail()'),
 ("atomic.addE-missing-to", P2, E1, 'g.V().has("uid",1).addV("z").property("uid",50).addE("r").to(__.V().has("uid",9999))'),
 ("control.addV", P2, E1, 'g.addV("z").property("uid",50)'),
 ("control.drop", P2, E1, 'g.V().has("uid",1).drop()'),
]
with open(sys.argv[1], "w") as f:
    for i, (k, v, e, q) in enumerate(C):
        f.write(json.dumps({"id": i + 1, "kind": k, "seed": {"v": v, "e": e}, "q": q, "term": "toList"}) + "\n")
print(len(C), "min cases")
