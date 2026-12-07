"""#11373 end to end with PyMongo against a server that runs the MongoDB wire plugin. usage: pm11373.py PORT PASSWORD"""
import sys
import pymongo
from pymongo import MongoClient

PORT, PW = int(sys.argv[1]), sys.argv[2]
ok = fail = 0


def step(name, fn, expect=None):
    global ok, fail
    try:
        got = fn()
    except Exception as e:  # noqa: BLE001 - every failure is a result here
        fail += 1
        print(f"STEP {name}: FAIL {type(e).__name__}: {str(e)[:260]}")
        return None
    if expect is not None and got != expect:
        fail += 1
        print(f"STEP {name}: FAIL got {got!r}, expected {expect!r}")
        return None
    ok += 1
    print(f"STEP {name}: OK {got!r}")
    return got


print("pymongo", pymongo.version)


# 1. the snippet of the issue, verbatim apart from the port (default authentication mechanism)
def issue_snippet():
    c = MongoClient(f"mongodb://root:{PW}@127.0.0.1:{PORT}/", serverSelectionTimeoutMS=5000)
    c["bench"]["t"].insert_one({"a": 1})
    return "insert_one acknowledged"


step("issue snippet, default auth", issue_snippet)


# 2. the handshake itself
def hello():
    c = MongoClient(f"mongodb://127.0.0.1:{PORT}/", serverSelectionTimeoutMS=5000)
    h = c.admin.command("ismaster")
    return {"minWireVersion": h.get("minWireVersion"), "maxWireVersion": h.get("maxWireVersion")}


step("isMaster without credentials", hello)

# 3. the statements of the protocol check, with SASL PLAIN (the only mechanism the plugin offers)
try:
    c = MongoClient(f"mongodb://root:{PW}@127.0.0.1:{PORT}/?authMechanism=PLAIN", serverSelectionTimeoutMS=5000)
    col = c["bench"]["v11373"]
    step("PLAIN connect (ping)", lambda: c["bench"].command("ping").get("ok"), 1.0)
    col.delete_many({})
    step("insert_one", lambda: col.insert_one({"a": 1, "g": "x"}).acknowledged, True)
    step("insert_many 4", lambda: len(col.insert_many([{"a": 2, "g": "x"}, {"a": 3, "g": "y"}, {"a": 4, "g": "x"}, {"a": 5, "g": "y"}]).inserted_ids), 4)
    step("find a>=2", lambda: len(list(col.find({"a": {"$gte": 2}}))), 4)
    step("update_one $set", lambda: col.update_one({"a": 1}, {"$set": {"b": 10}}).modified_count, 1)
    step("read back b", lambda: col.find_one({"a": 1}).get("b"), 10)
    step("count_documents", lambda: col.count_documents({}), 5)
    step("aggregate $group", lambda: sorted((d["_id"], d["n"]) for d in col.aggregate([{"$group": {"_id": "$g", "n": {"$sum": 1}}}])), [("x", 3), ("y", 2)])
    step("delete_many a>=4", lambda: col.delete_many({"a": {"$gte": 4}}).deleted_count, 2)
    step("count_documents after", lambda: col.count_documents({}), 3)
except Exception as e:  # noqa: BLE001
    fail += 1
    print(f"STEP PLAIN session: FAIL {type(e).__name__}: {str(e)[:260]}")
print(f"SUMMARY pymongo={pymongo.version} ok={ok} fail={fail}")
