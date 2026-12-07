#!/usr/bin/env python3
"""gen_data.py OUT.json [SEED] -> {"T": [...3000 rows...], "U": [...60 rows...]}  (null = key present with null; every column has nulls)"""
import json, random, sys
rnd = random.Random(int(sys.argv[2]) if len(sys.argv) > 2 else 7)
N = int(sys.argv[3]) if len(sys.argv) > 3 else 3000
INTS = list(range(-12, 13)) * 3 + [0] * 20 + [100, -100, 1000, 65536, 2147483647, -2147483648, 2147483646]
LONGS = [0, 1, -1, 2, -2, 10, 255, 2**31, -2**31 - 1, 2**53, 2**53 + 1, -2**53, -2**53 - 1, 2**53 - 1, 2**62, -2**62, 2**63 - 1, -2**63 + 1, 1000000007, -1000000007]
DBLS = [0.0, 0.5, -0.5, 1.5, -1.5, 1.0, -1.0, 2.0, -2.25, 1e10, -1e10, 1.0 / 64, -1.0 / 1024, 100.0, -100.0, 0.75, 7.0, 1e9, 12345.6171875, 3.140625]   # binary fractions only: sums are exact, so engines cannot differ by summation order
STRS = ["", " ", "  ", "a", "A", "b", "B", "ab", "AB", "aB", "Ab", "abc", "ABC", "Abc", " abc", "abc ", " abc ", "ä", "Ä", "é", "É", "ß", "日本語", "日", "😀", "a😀", "Ａ",
        "a_b", "a%b", "a?b", "x\\y", "10", "9", "1e3", "0", "-1", "null", "NULL", "true", "z", "zz", "Z", "abcabc", "b a", "ba", "aaa", "AAA", "İ", "i", "I", "ı", "ǅ", "ǆ"]
def maybe(p, v): return None if rnd.random() < p else v
def rstr():
    if rnd.random() < 0.55: return rnd.choice(STRS)
    return "".join(rnd.choice("abAB_%? éz") for _ in range(rnd.randint(0, 5)))
T = []
for i in range(N):
    T.append({"id": i,
              "i": maybe(0.12, rnd.choice(INTS)),
              "l": maybe(0.15, rnd.choice(LONGS) if rnd.random() < 0.7 else rnd.randint(-50, 50)),
              "d": maybe(0.12, rnd.choice(DBLS) if rnd.random() < 0.6 else round(rnd.uniform(-100, 100) * 64) / 64),
              "s": maybe(0.12, rstr()),
              "b": maybe(0.12, rnd.random() < 0.5),
              "g": maybe(0.08, rnd.choice([0, 0, 0, 1, 1, 2, 3, 4, 5, -1]))})
U = [{"id": i, "k": maybe(0.2, rnd.randint(0, 25)), "v": maybe(0.1, round(rnd.uniform(-5, 5), 2)), "w": maybe(0.2, rnd.choice(STRS))} for i in range(60)]
json.dump({"T": T, "U": U}, open(sys.argv[1], "w", encoding="utf-8"), ensure_ascii=False)
