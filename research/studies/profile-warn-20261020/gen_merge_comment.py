# REMOVE WHEN: the merge comment on #10469 is posted. Writes merge-10469.md from out/out-0efb8be908-{25,21}.txt (no typed numbers).
import re
M, H = '0efb8be908', '3d71470976'
def norm(p):
    return [re.sub(r'\(build [^)]*\)|engine=[0-9.]+-SNAPSHOT', '', l).strip() for l in open(p, errors='replace') if re.search('RESULT|PARTIALLY|WARN', l)]
for j in (25, 21):
    assert norm(f'out/out-{M}-{j}.txt') == norm(f'out/out-{H}-{j}.txt'), j
t = open(f'out/out-{M}-25.txt', errors='replace').read()
lr = re.search(r'\[-Darcadedb\.profile=low-ram \] RESULT .*?MAX_PAGE_RAM=(\S+) pageManager\.maxRAM=(\S+)', t)
dflt = re.search(r'\[-Dx=1 \] RESULT .*?MAX_PAGE_RAM=(\S+) pageManager\.maxRAM=(\S+)', t)
lost = re.findall(r'RESULT (\S+) lost=(\d+)', t)
warn = sum(open(f'out/out-{M}-{j}.txt', errors='replace').read().count('PARTIALLY') for j in (25, 21))
assert lr and dflt and lost and all(n == '0' for _, n in lost) and warn == 0
body = (f"Verified on the merge `{M}` (CI jars), embedded, JDK 25 and 21 identical: `-Darcadedb.profile=low-ram` as a JVM flag gives `MAX_PAGE_RAM={lr[1]}` and the page manager's `maxRAM={lr[2]}` (the default run gives {dflt[1]}), the same with GlobalConfiguration loaded first, "
        f"no profile setting is lost for {', '.join(p for p, _ in lost)}, and the spurious PARTIALLY-applied warning does not appear ({warn} occurrences); the outputs match the head we checked (`{H}`) except the build string.\n")
assert ', ' not in body; open('merge-10469.md', 'w').write(body); print(body)
