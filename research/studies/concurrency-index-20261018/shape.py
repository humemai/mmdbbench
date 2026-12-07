# REMOVE WHEN: the UNIQUE index issue is filed. Prints "<duplicate-key cases> <of them vacate+two claims> <all broken>" from out/utrace-cdaade99c1.txt.
import re, pathlib
t = (pathlib.Path(__file__).resolve().parent / "out/utrace-cdaade99c1.txt").read_text().splitlines()
held = fits = total = 0
for i, l in enumerate(t):
    if " BROKEN " not in l: continue
    total += 1
    m = re.match(r"RESULT seed \d+ BROKEN .*: key (\S+) held by", l)
    if not m: continue
    held += 1; key = m.group(1); ops = t[i + 1].split(": ", 1)[1].split("; ")
    vac = any((o.startswith("delete") and f"(k was {key})" in o) or re.match(rf"update \S+ k {key} -> (?!{key}$)", o) for o in ops)
    claims = sum(1 for o in ops if re.match(rf"insert \S+ k={key}$", o) or re.match(rf"update \S+ k \S+ -> {key}$", o))
    fits += vac and claims >= 2
print(held, fits, total)
