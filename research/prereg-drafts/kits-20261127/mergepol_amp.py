"""mergepol_amp.py: the rows that merges build under the merge rule of TieredIndex.pickMerge, counted for the candidate of the tiervec#4 study.
Arithmetic only: a seal takes the whole tail once it holds 2000 rows, one task runs at a time, and a task takes rows / speed seconds (speed in
rows per second; 0 means instant). It measures nothing. Checked against the paced smoke of CI (job 140209219555 of tiervec#148: base 3000,
2000 inserts, tail 200, ratio 0.05): the harness printed 7 merges into the largest, whole amplification 13.6 and window 15.30; this model gives
7, 13.6 and 14.5 to 15.0. Run: uv run --no-project --python 3.12 python -I -B mergepol_amp.py"""


def pick(segs: list[int], max_segments: int, fan: int, ratio: float):
    ns = len(segs)
    if ratio > 0 and ns >= 2:
        big = max(range(ns), key=lambda i: (segs[i], -i))
        if sum(segs) - segs[big] > ratio * segs[big]:
            return list(range(ns))
    if ns > max_segments:
        cand = list(range(ns))
        if ratio > 0 and max_segments >= 2:
            big = max(range(ns), key=lambda i: (segs[i], -i))
            cand.remove(big)
        cand.sort(key=lambda i: segs[i])
        k = min(max(2, ns - max_segments + 1, min(fan, len(cand))), len(cand))
        return cand[:k]
    return None


def run(inserts: int, rate: float, speed: float, ratio: float = 0.10, base: int = 100_000, tail_limit: int = 2000):
    """(window amplification or None, merges into the largest while the writer ran, whole amplification, busy share)"""
    segs = [base]
    t, tail, added, merged, busy = 0.0, 0, 0, 0, 0.0
    big = []  # (adds, merged rows) at the end of every merge into the largest segment while the writer runs
    end = inserts / rate

    def advance(to: float):
        nonlocal t, tail, added
        now = min(inserts, int(to * rate + 1e-9))
        tail += now - added
        added = now
        t = to

    while True:
        if tail >= tail_limit:
            n = tail
            tail = 0
            if speed:
                busy += max(0.0, min(t + n / speed, end) - t)
                advance(t + n / speed)
            segs.append(n)
            continue
        due = pick(segs, 2, 2, ratio)
        if due:
            rows = sum(segs[i] for i in due)
            into_big = max(range(len(segs)), key=lambda i: (segs[i], -i)) in due
            if speed:
                busy += max(0.0, min(t + rows / speed, end) - t)
                advance(t + rows / speed)
            merged += rows
            segs = [s for i, s in enumerate(segs) if i not in due]
            segs.append(rows)
            if into_big and t <= end:
                big.append((added, merged))
            continue
        if added >= inserts:
            break
        advance((added + tail_limit - tail) / rate)
    amp = (big[-1][1] - big[0][1]) / (big[-1][0] - big[0][0]) if len(big) >= 5 else None
    return amp, len(big), merged / inserts, busy / end


def main() -> None:
    print("CI smoke settings, speed 0 / 14000 / 27000 rows/s:")
    for v in (0, 14_000, 27_000):
        amp, n, whole, _ = run(2000, 500, v, ratio=0.05, base=3000, tail_limit=200)
        print(f"  merges into the largest {n}, window {amp:.2f}, whole {whole:.2f}")
    print("candidate (maxSegments 2, mergeFan 2, ratio 0.10), 80000 inserts, every speed from 500 rows/s to the merge rate cap of 50000, step 100")
    for name, rate in (("dbpedia768", 100), ("sift128", 400)):
        got = {v: run(80_000, rate, v) for v in range(500, 50_001, 100)}
        keeps = [v for v, r in got.items() if r[3] <= 0.8]
        windows = [got[v][0] for v in keeps if got[v][0] is not None]
        none = [v for v in keeps if got[v][0] is None]
        over = [v for v in keeps if got[v][0] is not None and got[v][0] > 13]
        print(f"  {name}: busy share at most 0.8 from {min(keeps)} rows/s; window there {min(windows):.2f} to {max(windows):.2f} (instant "
              f"{run(80_000, rate, 0)[0]:.2f}); merges into the largest {sorted({got[v][1] for v in keeps})}; no window from "
              f"{min(none)} to {max(none)} rows/s; window above 13 from {min(over)} rows/s")


if __name__ == "__main__":
    main()
