import json, sys
for f in sys.argv[1:]:
    d = json.load(open(f))
    print(f)
    for v, files in sorted(d["releases"].items(), key=lambda kv: min((x["upload_time"] for x in kv[1]), default="")):
        if not files: continue
        print(" ", v, min(x["upload_time"] for x in files), [x["filename"].split("-",2)[-1] for x in files if x["filename"].endswith(".whl")][:6])
