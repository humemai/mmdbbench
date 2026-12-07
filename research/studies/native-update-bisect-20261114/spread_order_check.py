#!/usr/bin/env python3
"""REMOVE WHEN: the native-update-bisect study (README.md here) is finished.
spread_order_check.py [--table] (README amendment 6): checks the REGISTERED ROUND ORDER of the variant "spread" (the bash function spread_perm of env-spread.sh) against an independent Python implementation of the rule written in the README, and asserts the balance properties the README claims:
  - round k (k = 0 .. 41, two periods and more) is the same arm string in both implementations;
  - rounds 1..14 (one period; round 0 is the dropped warm-up) and again 15..28: every one of the seven non-A arms stands in each of the seven non-A slots exactly twice in the forward direction... (see the counts below), A is first in every odd round and last in every even round,
    the rounds (2j-1, 2j) are exact mirror images of each other (a palindrome, so A bookends the pair and the distance from A to any arm is the same before and after it), and every ordered pair of adjacent non-A arms occurs exactly twice per period;
  - all eight arms occur exactly once in every round.
--table prints the table of rounds 0 .. MAXR of run_spread.sh for the README. Exit 0 = all checks passed.
Run: uv run --no-project --python 3.12 python -I spread_order_check.py [--table]"""
import collections
import os
import re
import subprocess
import sys

H = os.path.dirname(os.path.abspath(__file__))
ARMS = "AZPBEFGH"
OTHERS = "ZPBEFGH"
ZIGZAG = (0, 1, 6, 2, 5, 3, 4)


def order(k):
    """the rule of the README, written again in Python: pair index j = ((k + 1) // 2) mod 7, the seven non-A arms in the zigzag shifted by j; odd round: A first; even round: reversed, A last."""
    j = ((k + 1) // 2) % 7
    s = "".join(OTHERS[(z + j) % 7] for z in ZIGZAG)
    return "A" + s if k % 2 == 1 else s[::-1] + "A"


def bash_orders(n):
    env = dict(os.environ, NUB_ENV_VARIANT="env-spread.sh")
    out = subprocess.run(["bash", "-c", f'. "{H}/env.sh"; for k in $(seq 0 {n - 1}); do echo "$k $(spread_perm "$k")"; done'], capture_output=True, text=True, env=env, check=True).stdout.split("\n")
    return {int(a): b for a, b in (ln.split() for ln in out if ln.strip())}


def main():
    maxr = int(re.search(r"MAX=\$\{MAXR:-(\d+)\}", open(os.path.join(H, "run_spread.sh")).read()).group(1))
    nplan = int(re.search(r"N=\$\{NROUNDS:-(\d+)\}", open(os.path.join(H, "run_spread.sh")).read()).group(1))
    n = 42
    b = bash_orders(n)
    assert len(b) == n and all(b[k] == order(k) for k in range(n)), [(k, b.get(k), order(k)) for k in range(n) if b.get(k) != order(k)][:3]
    for k in range(n):
        assert sorted(order(k)) == sorted(ARMS), (k, order(k))
        assert (order(k)[0] == "A") == (k % 2 == 1) and (order(k)[-1] == "A") == (k % 2 == 0), k
    for k in range(1, n - 1, 2):
        assert order(k)[::-1] == order(k + 1), (k, order(k), order(k + 1))   # rounds (2j-1, 2j) are mirror images
    for start in (1, 15):
        rounds = [order(k) for k in range(start, start + 14)]
        for direction in (1, 0):   # odd rounds (A first) and even rounds (A last)
            sel = [o for o, k in zip(rounds, range(start, start + 14)) if k % 2 == direction]
            for arm in OTHERS:
                slots = collections.Counter(o.index(arm) for o in sel)
                assert set(slots) == set(range(1, 8)) if direction else set(slots) == set(range(0, 7)), (arm, slots)
                assert set(slots.values()) == {1}, (arm, slots)   # once in each of the seven slots in each direction
        pairs = collections.Counter()
        for o in rounds:
            for x, y in zip(o, o[1:]):
                if "A" not in (x, y):
                    pairs[(x, y)] += 1
        assert len(pairs) == 42 and set(pairs.values()) == {2}, (len(pairs), set(pairs.values()))   # every ordered pair of the six-over-seven non-A arms, twice
    print(f"spread order ok: spread_perm of env-spread.sh equals the independent rule for rounds 0..{n - 1}; one period = 14 rounds; planned rounds 0..{nplan}, cap round {maxr}")
    if "--table" in sys.argv:
        print("round | order (first arm runs first) | A")
        for k in range(maxr + 1):
            print(f"{k} | {order(k)} | {'first' if k % 2 else 'last'}{' (warm-up, dropped by ab.py)' if k == 0 else ''}")


if __name__ == "__main__":
    main()
