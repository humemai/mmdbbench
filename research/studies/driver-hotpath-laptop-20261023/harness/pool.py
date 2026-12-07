# Pool several coordinator output dirs into one runs.jsonl for analyze.py (rep numbers of the n-th dir are offset by 100*n so repetitions stay distinct;
# the slot-selection and the quiet cut of analyze.py then work per repetition, i.e. per batch and rep). usage: pool.py OUT DIR1 DIR2 ...
import json, os, sys
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
with open(out + "/runs.jsonl", "w") as f:
    for n, d in enumerate(sys.argv[2:]):
        for ln in open(d + "/runs.jsonl"):
            r = json.loads(ln); r["rep"] += 100 * n; r["batch"] = d; f.write(json.dumps(r) + "\n")
