#!/usr/bin/env python3
"""laneset.py: the owner's rule 'a number counts only if its lane set (real lanes plus fillers) was constant over the whole study', as a script over the noise log.

  laneset.py segments NOISE.jsonl                         the stretches of constant lane set (hash of lanes.py's `lane_set` field in every noise record)
  laneset.py filter ROUNDS.jsonl NOISE.jsonl --out F [--min-rounds 11]   keep the rounds that lie inside ONE segment (the one with most rounds); exit 3 when no segment has --min-rounds (10 clean pairs + round 0)
  laneset.py --selftest

A round is one ab.py JSONL row group (arms with t0 and t1, UTC epoch seconds). The lane set of a sample is what lanes.py's noise sampler saw: every alive lane run of the root (kind study or corunner) and every
registered co-runner process by name and count (the bwhog filler shows as proc:bwhogxN). A segment ends at the first sample whose hash differs. Rounds that overlap a change are in no segment and are dropped (they are
'thrown out', never repaired); the study is valid on the best segment if it has enough rounds, else it continues in the next wave. REMOVE WHEN: the lane qualification is recorded."""
import json
import sys


def segments(records):
    recs = sorted((r for r in records if "lane_set_hash" in r and "ts" in r), key=lambda r: r["ts"])
    out = []
    for r in recs:
        if out and out[-1]["hash"] == r["lane_set_hash"]:
            out[-1]["end"] = r["ts"]
            out[-1]["n"] += 1
        else:
            if out:
                out[-1]["end"] = r["ts"]          # the change happens between the last sample of the old set and this one
            out.append({"hash": r["lane_set_hash"], "lane_set": r.get("lane_set", []), "start": r["ts"], "end": r["ts"], "n": 1})
    return out


def rounds_of(rows):
    by = {}
    for r in rows:
        if "round" in r and "t0" in r and "t1" in r:
            w = by.setdefault(r["round"], [r["t0"], r["t1"]])
            w[0], w[1] = min(w[0], r["t0"]), max(w[1], r["t1"])
    return by


def best_segment(rows, segs, slack=2.5):
    """(segment, rounds inside it): a round is inside when its whole window lies within [start - slack, end + slack]."""
    best, rounds = None, {}
    by = rounds_of(rows)
    for s in segs:
        inside = sorted(k for k, (t0, t1) in by.items() if t0 >= s["start"] - slack and t1 <= s["end"] + slack)
        if best is None or len(inside) > len(rounds):
            best, rounds = s, inside
    return best, rounds


def keep_rows(rows, rounds):
    keep = set(rounds)
    return [r for r in rows if r.get("round") in keep]


def selftest():
    def rec(ts, h, ls=None):
        return {"ts": ts, "lane_set_hash": h, "lane_set": ls or [h]}
    noise = [rec(t, "A") for t in range(0, 100, 2)] + [rec(t, "B") for t in range(100, 160, 2)]
    segs = segments(noise)
    assert [s["hash"] for s in segs] == ["A", "B"] and segs[0]["start"] == 0 and segs[0]["end"] == 100 and segs[1]["start"] == 100 and segs[1]["n"] == 30
    rows = []
    for k in range(0, 14):                                                    # 14 rounds of 10 s: 0-9 in A (t 0..99), round 9 spans the change at 100? 90..100 inside A, 10 spans 100..110 inside B
        for arm, off in (("A", 0), ("B", 3), ("Z", 6)):
            rows.append({"round": k, "arm": arm, "t0": k * 10 + off, "t1": k * 10 + off + 3})
    best, inside = best_segment(rows, segs)
    assert best["hash"] == "A" and inside == list(range(0, 10)), inside      # 10 rounds in the first stretch, 4 in the second
    assert len(keep_rows(rows, inside)) == 30 and {r["round"] for r in keep_rows(rows, inside)} == set(inside)
    # a round that straddles the change belongs to no segment
    straddle = [{"round": 99, "arm": "A", "t0": 95, "t1": 99}, {"round": 99, "arm": "B", "t0": 101, "t1": 105}]
    assert best_segment(straddle, segs, slack=0.5)[1] == []
    # a constant lane set is one segment covering everything
    one = segments([rec(t, "A") for t in range(0, 50, 2)])
    assert len(one) == 1 and best_segment(rows[:9], one)[1] == [0, 1, 2]
    assert segments([{"ts": 1}]) == []                                          # records from an older sampler carry no lane set: unknown, never a segment
    print("laneset selftest ok")


def main(argv):
    if argv[:1] == ["--selftest"]:
        selftest()
        return 0
    if argv[:1] == ["segments"] and len(argv) == 2:
        for s in segments([json.loads(x) for x in open(argv[1]) if x.strip()]):
            print(f"{s['start']:.0f}-{s['end']:.0f} n={s['n']} hash={s['hash']} {s['lane_set']}")
        return 0
    if argv[:1] == ["filter"] and len(argv) >= 3:
        rows = [json.loads(x) for x in open(argv[1]) if x.strip()]
        segs = segments([json.loads(x) for x in open(argv[2]) if x.strip()])
        best, inside = best_segment(rows, segs)
        need = int(argv[argv.index("--min-rounds") + 1]) if "--min-rounds" in argv else 11
        with open(argv[argv.index("--out") + 1], "w") as fh:
            for r in keep_rows(rows, inside):
                fh.write(json.dumps(r) + "\n")
        total = len(rounds_of(rows))
        print(f"lane set segments {len(segs)}; best segment {best['hash'] if best else None} holds {len(inside)} of {total} rounds (need {need})")
        return 0 if len(inside) >= need else 3
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
