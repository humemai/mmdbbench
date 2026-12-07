# REMOVE WHEN: the verification comment on PR #10508 is posted. Writes verify-10508.md from out/RoStale-<head>-{25,21}.txt (no typed numbers).
import re, sys
S = sys.argv[1]
def rows(j):
    t = open(f'out/RoStale-{S}-{j}.txt', errors='replace').read()
    sc = re.search(r'RESULT scenario rw_closes_then_ro_closes \|.*?files rewritten by ro close\(\): ([^|]+)\|\s*last-tx-id\.bin (\d+) -> (\d+)', t)
    ck = re.search(r'RESULT rw_closes_then_ro_closes \| check \| round1 \| count\(\*\)=(\d+) countType=(\d+) scan=(\d+).*?totalErrors=(\d+)', t)
    return sc, ck, re.sub(r'\(build [^)]*\)', '', t)
r = {j: rows(j) for j in (25, 21)}
B = 'out/RoStale-7691ae7571-25.txt'
bk = re.search(r'RESULT rw_closes_then_ro_closes \| check \| round1 \| count\(\*\)=(\d+) countType=(\d+) scan=(\d+).*?totalErrors=(\d+)', open(B, errors='replace').read())
assert bk and bk[4] != '0', 'base did not show the bug'
assert all(v[0] and v[1] for v in r.values()), 'pattern missing'
sc, ck = r[25][0], r[25][1]
assert sc[1].strip() == 'none' and ck[1] == ck[2] == ck[3] and ck[4] == '0', (sc.groups(), ck.groups())
assert [x.groups() for x in (r[21][0], r[21][1])] == [x.groups() for x in (sc, ck)], 'JDK 21 differs'
body = (f"Verified on this head (`{S}`, CI jars) with the two-process `RoStale.java` from #10507, JDK 25 and 21 identical: in the order that went wrong (the read-write process commits 500 records and closes, then the READ_ONLY process closes), the READ_ONLY close rewrites {sc[1].strip()} of the files, `last-tx-id.bin` stays at {sc[3]}, and the next read-write open answers `count(*)` {ck[1]}, `countType` {ck[2]} and a scan of {ck[3]} with `CHECK DATABASE` totalErrors {ck[4]}; on `7691ae7571` the same sequence gave {bk[1]} / {bk[2]} / {bk[3]} and {bk[4]} {'error' if bk[4] == '1' else 'errors'}.\n")
assert ', ' not in body; open('verify-10508.md', 'w').write(body); print(body)
