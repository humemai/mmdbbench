import sys, time, numpy as np, pyarrow as pa, pyarrow.csv as pc
import arcadedb_embedded as a
arm, path, dbdir = sys.argv[1], sys.argv[2], sys.argv[3]
heap = "5g"
db = a.create_database(dbdir, jvm_kwargs={"heap_size": heap, "jvm_args": f"-Xms{heap}"})
if arm == "native":
    db.command("sql", "CREATE TIMESERIES TYPE Point TIMESTAMP ts TAGS (host STRING) FIELDS (uu DOUBLE, us DOUBLE, ui DOUBLE) COMPACTION_INTERVAL 1 HOURS")
else:
    db.command("sql", "CREATE DOCUMENT TYPE Point")
    for c, t in (("host","STRING"),("ts","LONG"),("uu","DOUBLE"),("us","DOUBLE"),("ui","DOUBLE")):
        db.command("sql", f"CREATE PROPERTY Point.{c} {t}")
    db.command("sql", "CREATE INDEX ON Point (host, ts) UNIQUE")
rd = pc.open_csv(path, read_options=pc.ReadOptions(column_names=["h","t","u","s","i"], block_size=8<<20),
    parse_options=pc.ParseOptions(delimiter="\t"),
    convert_options=pc.ConvertOptions(column_types={"h":pa.string(),"t":pa.int64(),"u":pa.float64(),"s":pa.float64(),"i":pa.float64()}))
t0=time.time(); n=0
ex = db.async_executor() if arm=="native" else None
buf=[]
def flush(tb):
    global n
    h=tb.column("h").to_pylist(); t=tb.column("t").to_numpy()*1000
    u=tb.column("u").to_numpy(); s=tb.column("s").to_numpy(); i=tb.column("i").to_numpy()
    if arm=="native":
        ex.append_samples("Point", t, h, u, s, i, primitive=True)
    else:
        ts=tb.column("t").to_pylist();
        db.insert_many("Point", ({"host":h[k],"ts":ts[k],"uu":float(u[k]),"us":float(s[k]),"ui":float(i[k])} for k in range(len(h))), commit_every=10000)
    n+=len(h)
for b in rd:
    flush(pa.Table.from_batches([b]))
    if n % 2_000_000 < 150000: print(n, round(time.time()-t0), flush=True)
if ex: ex.wait_completion()
print("ingest_s", time.time()-t0, "points", n, flush=True)
if arm=="native":
    import json
    for _ in range(600):
        r=db.query("sql","SELECT FROM schema:types WHERE name = 'Point'").to_json_list()
        import re; m=sum(int(re.search(r"mutableSamples\"?\s*[:=]\s*(\d+)",sh if isinstance(sh,str) else json.dumps(sh)).group(1)) for x in r for sh in x["shards"])
        if m==0: break
        time.sleep(1)
    print("mutable_left", m, "settle_s", time.time()-t0)
db.close()
