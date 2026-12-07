p="/tmp/claude-1000/-home-tk-repos-humemai/abf075fb-1ac0-4818-b275-508b780acf16/scratchpad/radar/radar_build.py"
s=open(p).read()
def rep(old,new):
    global s
    assert s.count(old)==1,(old,s.count(old))
    s=s.replace(old,new)
rep('''p2cells = {(a, cellkey(r, dc)) for a, rk, s, r, dc in allrows if s == "post2"}
kept = [t for t in allrows if not (t[2] == "base26.11.1" and (t[0], cellkey(t[3], t[4])) in p2cells)]''',
'''p2cells = {(a, cellkey(r, dc)) for a, rk, s, r, dc in allrows if s == "post2"}
# post2 rows hold the load phase only (cell-paths.md section 5): post2 values replace the base values of the load metrics
# (build_s, ingest_s, index_s) of that arm and cell; every other metric keeps the base rows.
P2_METRICS = {"build_s", "ingest_s", "index_s"}
kept = [(a + "#p2" if s == "post2" else a, rk, s, r, dc) for a, rk, s, r, dc in allrows]''')
rep('''with open(OUT + "tidy.csv", "w", newline="") as f:''','''# merge post2 load-metric values over the base ones
for (cell, m, arm) in [k for k in list(tidy) if k[2].endswith("#p2")]:
    t = tidy.pop((cell, m, arm))
    if m in P2_METRICS and t["vals"]:
        t["src"] = {"post2"}
        tidy[(cell, m, arm[:-3])] = t
tidy = collections.defaultdict(lambda: {"vals": [], "seen": 0, "ranked": True, "src": set(), "reps": []}, tidy)

with open(OUT + "tidy.csv", "w", newline="") as f:''')
# digest agreement
rep('''    rank_rows.append(dict(''','''    dg = ""
    mb = re.sub(r"_p50_ms$|_ms$", "", m)
    da, dp = DIG.get((cell, mb, best_adb)), DIG.get((cell, mb, best_peer))
    if da and dp:
        dg = "digest-match" if da & dp else "digest-DIFF"
    rank_rows.append(dict(digest=dg, ''')
rep('''rows = []  # (arm, ranked, src, row)''','''DIG = collections.defaultdict(set)
rows = []  # (arm, ranked, src, row)''')
rep('''def row_ok(r):''','''def collect_digests(arm, cell, r):
    for k, v in r.items():
        if k.startswith("res_") and k.endswith("_digest") and v:
            DIG[(cell, k[4:-7], arm[:-3] if arm.endswith("#p2") else arm)].add(str(v))


def row_ok(r):''')
rep('''    for m, v in r.items():
        d = direction(m)''','''    if row_ok(r):
        collect_digests(arm, cell, r)
    for m, v in r.items():
        d = direction(m)''')
open(p,"w").write(s)
