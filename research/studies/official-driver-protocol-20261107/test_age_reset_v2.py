# REMOVE WHEN: the v2 rerun (RERUN-v2.md) is reported or dropped. Offline test of the Person.age block of client-v2/speed_client.py against an in-memory fake of the three statements it sends (no server, no container, no harness run).
# It checks the logic only (chunked exact read, per-value UPDATE, digest equals the seed, STATE-DRIFT on a failed UPDATE, an extra or a missing row). It does NOT check the SQL against ArcadeDB: the dry run is that test.
# Run: cd <this folder> && uv run --no-project --offline --with numpy==2.5.3 python -I test_age_reset_v2.py "$PWD" client-v2/speed_client.py
import hashlib, re, sys
S, FILE = sys.argv[1], sys.argv[2]
sys.path.insert(0, S + "/inputs/harness")
from common import DB, INSERT_BASE, N_PERSONS, persons  # noqa: E402
import routes as R  # noqa: E402  (PID: the ids cy.update1 writes)
src = open(FILE, encoding="utf-8").read()
block = src[src.index("# ---- v2 (RERUN-v2.md)"):src.index("def cleanup():")]

class Fake:
    def __init__(self): self.db = {i: a for i, _n, a, _c, _g in persons()}; self.fail_update = False; self.calls = 0
class Resp:
    def __init__(self, r): self.r = r
    def raise_for_status(self): pass
    def json(self): return {"result": self.r}
def run(fake, cmd):
    fake.calls += 1
    m = re.match(r"SELECT id, age FROM Person WHERE id >= (\d+) AND id < (\d+)$", cmd)
    if m: return [{"id": i, "age": fake.db[i]} for i in range(int(m[1]), int(m[2])) if i in fake.db]
    if cmd == "SELECT count(*) AS n FROM Person": return [{"n": len(fake.db)}]
    m = re.match(r"UPDATE Person SET age = (\d+) WHERE id IN \[([\d,]+)\]$", cmd)
    if m:
        if fake.fail_update: raise RuntimeError("500 syntax error")
        for i in map(int, m[2].split(",")):
            if i in fake.db: fake.db[i] = int(m[1])   # an UPDATE never creates a row
        return [{"count": len(m[2].split(","))}]
    raise AssertionError("unexpected statement: " + cmd)

def load(fake):
    class S_:
        def post(self, url, json=None, timeout=None): return Resp(run(fake, json["command"]))
    ns = {"hashlib": hashlib, "DB": DB, "INSERT_BASE": INSERT_BASE, "N_PERSONS": N_PERSONS, "persons": persons, "_chk": S_(), "_base": "http://x/api/v1"}
    ns["chk"] = lambda cmd, endpoint="command", language="sql", params=None: run(fake, cmd)
    exec(block, ns)
    return ns

seed = None
# 1 clean state: one exact read, no reset, start digest == seed digest (the loader's state is persons())
f = Fake(); ns = load(f); ns["reset_ages"](); st = ns["AGE_STATE"]; seed = st["seed_digest"]
assert st["start_digest"] == st["seed_digest"] == st["end_digest"] and st["resets"] == 0 and st["checks"] == 1 and st["rows_reset"] == 0, st
print("1 clean ok", st)
# 2 B dirtied the ages (what cy.update1 does to PID[0..5999]): reset restores every row, digest equals the seed
f = Fake(); ns = load(f); salt = 333
for i, pid in enumerate(R.PID): f.db[pid] = (salt + i) % 997 + 10
dirty = sum(1 for i, _n, a, _c, _g in persons() if f.db[i] != a)
ns["reset_ages"](); st = ns["AGE_STATE"]
assert st["start_digest"] != seed and st["end_digest"] == seed == st["seed_digest"] and st["resets"] == 1 and st["rows_reset"] == dirty and st["checks"] == 2, st
assert all(f.db[i] == a for i, _n, a, _c, _g in persons())
ns["reset_ages"](); assert ns["AGE_STATE"]["resets"] == 1   # second call: nothing left to reset
print("2 dirty ok: rows reset", dirty, "of", N_PERSONS, "statements", f.calls)
# 3 the UPDATE fails: STATE-DRIFT with the first error in the message
f = Fake(); ns = load(f); f.fail_update = True; f.db[5] = 999
try: ns["reset_ages"](); raise SystemExit("3 FAILED: no raise")
except RuntimeError as e: assert "STATE-DRIFT" in str(e) and "500 syntax error" in str(e) and "1 rows differ" in str(e), e
print("3 failing UPDATE raises ok")
# 4 an extra row below INSERT_BASE (total != N_PERSONS), 5 a missing row, 6 a float where the seed has an int: all raise
for name, mut in (("extra row", lambda d: d.__setitem__(N_PERSONS + 5, 30)), ("missing row", lambda d: d.pop(77))):
    f = Fake(); ns = load(f); mut(f.db)
    try: ns["reset_ages"](); raise SystemExit("%s FAILED: no raise" % name)
    except RuntimeError as e: msg = str(e); assert "STATE-DRIFT" in msg, msg
    print("%s: raises ok (%s)" % (name, msg[:90]))

# 6 a float where the seed has an int is a difference the reset repairs (the UPDATE writes an int): counted, not raised
f = Fake(); ns = load(f); f.db[9] = float(f.db[9]); ns["reset_ages"](); st = ns["AGE_STATE"]
assert st["rows_reset"] == 1 and st["end_digest"] == st["seed_digest"] and type(f.db[9]) is int, st
print("6 float repaired ok")
