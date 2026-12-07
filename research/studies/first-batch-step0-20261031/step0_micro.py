#!/usr/bin/env python3
"""step0_micro.py: untimed micro-benchmark for step 0 of FIRST-BATCH-BINARY.md (2026-10-31). Run through the measurement lane only (MEASURE 1).

Question: how much of the native reply decode is the object_hook? codec.loads calls json.loads(text, object_hook=_hook), a Python call per
decoded object. Step 0 would skip the hook when the text holds no escaped tag (\\u0001: the encoder, NativeCodec.quote, escapes every char
below 0x20, so a tagged value always puts that escape in the text). Compares, on replies shaped like NativeCodec.batchOf output:
  hook    json.loads(text, object_hook=_hook)            (today, the real _hook of the installed wheel)
  nohook  ("\\\\u0001" not in text) and json.loads(text)   (step 0 for a tag-free reply, the substring test included)
Prints one RESULT line per (shape, variant): min and median per call over REPEATS repeats of LOOPS calls. A hypothesis, not a timed claim.
"""
import json, statistics, sys, timeit

from arcadedb._native import codec

TAG_ESC = "\\u0001"
LOOPS, REPEATS = int(sys.argv[1]) if len(sys.argv) > 1 else 200000, 7


def reply(rows):
    body = [{"name": f"n{i}", "n": i, "score": i * 0.5, "flag": i % 2 == 0} for i in range(rows)]
    meta = [[f"#3:{i}", "Person", "d"] for i in range(rows)]
    return json.dumps({"ok": True, "rs": 17, "rows": body, "meta": meta, "drained": True}, separators=(",", ":"))


def tagged(rows):
    t = json.loads(reply(rows))
    for r in t["rows"]:
        r["when"] = {"\u0001": ["D", "2026-10-31"]}
    return json.dumps(t, separators=(",", ":"))


def check():
    for rows in (1, 10, 1000):
        s = reply(rows)
        assert TAG_ESC not in s and json.loads(s) == json.loads(s, object_hook=codec._hook), rows
        u = tagged(rows)
        assert TAG_ESC in u, "the tagged reply must contain the escaped tag"
        assert json.loads(u, object_hook=codec._hook) != json.loads(u), "the hook must matter on a tagged reply"
    print("CHECK ok step0 (tag-free replies decode equal with and without the hook; tagged replies carry the escape)")


def main():
    check()
    for rows in (1, 10, 1000):
        s = reply(rows)
        n = max(200, LOOPS // rows)
        for name, fn in (("hook", lambda: json.loads(s, object_hook=codec._hook)), ("nohook", lambda: TAG_ESC not in s and json.loads(s))):
            t = [x / n * 1e6 for x in timeit.repeat(fn, number=n, repeat=REPEATS)]
            print(f"RESULT rows={rows} variant={name} loops={n} min_us={min(t):.3f} median_us={statistics.median(t):.3f} bytes={len(s)}")


if __name__ == "__main__":
    main()
