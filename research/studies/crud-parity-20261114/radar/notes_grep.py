import re
B="$REPOS/humemai/arcadedb-embedded-python/.notes/bench/"
E="${PAPER_NOTES:?set PAPER_NOTES to the private paper notes folder}/blueprint-evidence/"
files=[B+"DECISIONS.md",B+"OPEN-ITEMS.md",B+"BUGS.md",E+"evidence-benchmark.md",E+"evidence-engine.md"]
keys=["tpch10","TPC-H Q1|q1_ms","8260|8265","hop3f|3-hop","sqlite_vec|sqlite-vec","redis_dense|Redis","crud_insert|8492|one-row","ship_mode","CrateDB","5412","8537|8335|8523|8725","9165","budget-truncated|q1_censored|_censored","loses to|slower than DuckDB|DuckDB is faster|DuckDB.{0,40}faster","JVM wheel.*native|native.*slower than.*JVM|native wheel is"]
txt={f:open(f,errors="replace").read().split("\n") for f in files}
for k in keys:
    rx=re.compile(k,re.I); print("##",k)
    n=0
    for f,lines in txt.items():
        hits=[(i,l) for i,l in enumerate(lines,1) if rx.search(l)]
        if hits:
            i,l=hits[0]; m=rx.search(l); a=max(0,m.start()-110)
            print(f"  {f.split('/')[-1]}:{i} ({len(hits)} lines) ...{l[a:m.end()+190]}")
