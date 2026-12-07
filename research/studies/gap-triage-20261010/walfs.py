"""walfs.py DIR OUT.jsonl ROUNDS: does a file that already has its final size sync faster than one that grows by appending?
Arm A appends 4 KiB blocks and fdatasyncs after each; arm B overwrites a fallocate'd file in place with an fdatasync after each.
1000 writes per arm per round, arms interleaved (A,B,B,A by round), value = median ms per write. One JSON line per run for tools/ab.py.
REMOVE WHEN: DRAFT-issue-3 is filed or dropped."""
import json, os, statistics, sys, time
d, out, rounds = sys.argv[1], sys.argv[2], int(sys.argv[3])
N, BS = 1000, 4096
buf = os.urandom(BS)
def run(arm, path):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC)
    if arm == "B":
        os.posix_fallocate(fd, 0, N * BS)
        os.fsync(fd)
    lat = []
    for i in range(N):
        t = time.perf_counter()
        os.pwrite(fd, buf, i * BS)
        os.fdatasync(fd)
        lat.append((time.perf_counter() - t) * 1000)
    os.close(fd); os.unlink(path)
    return statistics.median(lat)
with open(out, "a") as f:
    for r in range(rounds + 1):
        order = "AB" if r % 2 == 0 else "BA"
        for arm in order:
            t0 = time.time()
            v = run(arm, os.path.join(d, f"wal-{arm}.bin"))
            f.write(json.dumps({"round": r, "arm": arm, "value": round(v, 4), "pkg_c": 0, "throttle": 0, "throttle_ms": 0, "t0": t0, "t1": time.time(), "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}) + "\n"); f.flush()
