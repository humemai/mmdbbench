p="/tmp/claude-1000/-home-tk-repos-humemai/abf075fb-1ac0-4818-b275-508b780acf16/scratchpad/radar/radar_build.py"
s=open(p).read()
def rep(old,new,cnt=1):
    global s
    assert s.count(old)==cnt,(old,s.count(old))
    s=s.replace(old,new)
rep('OUT = SP + "radar/"','CENSOR_OK = os.environ.get("INCLUDE_CENSORED") == "1"  # R2: keep budget-truncated reps (loop hit its budget, p50 of completed iterations)\nOUT = SP + "radar/" + ("r2_" if CENSOR_OK else "")')
rep('''        if row_ok(r) and not r.get(censor_flag(m)) and v > 0:
            t["vals"].append(v)''','''        if row_ok(r) and (CENSOR_OK or not r.get(censor_flag(m))) and v > 0:
            if r.get(censor_flag(m)):
                t["trunc"] = t.get("trunc", 0) + 1
            t["vals"].append(v)''')
rep('''adb_all={a: round(v, 6) for a, v in adbv.items()}, nbetter=len(better)))''','''adb_all={a: round(v, 6) for a, v in adbv.items()}, nbetter=len(better), adb_trunc=ta.get("trunc", 0), peer_trunc=tp.get("trunc", 0)))''')
rep('"tidy.csv"','"tidy.csv"')
open(p,"w").write(s)
