"""Assemble draft-N-slug.md from draft-src/N-slug.md: {{CODE:Name}} -> repro/Name.java verbatim,
{{OUT:Name}} -> out/final/Name-cecb-25.out verbatim. Also report how the other runs differ from cecb-25."""
import glob, os, re, sys
here = os.path.dirname(os.path.abspath(__file__))
for src in sorted(glob.glob(os.path.join(here, 'draft-src', '*.md'))):
    text = open(src).read()
    names = set(re.findall(r'\{\{(?:CODE|OUT):(\w+)\}\}', text))
    for n in names:
        code = open(os.path.join(here, 'repro', n + '.java')).read().rstrip('\n')
        out25 = open(os.path.join(here, 'out', 'final', n + '-cecb-25.out')).read().rstrip('\n')
        text = text.replace('{{CODE:%s}}' % n, code).replace('{{OUT:%s}}' % n, out25)
        base = out25.splitlines()
        for other in ('cecb-21', 'oct-25', '2691-25'):
            p = os.path.join(here, 'out', 'final', '%s-%s.out' % (n, other))
            lines = open(p).read().rstrip('\n').splitlines()
            diff = [(i, a, b) for i, (a, b) in enumerate(zip(base, lines)) if a != b]
            extra = len(lines) - len(base)
            print(f"{n} {other}: {len(diff)} differing lines (line 0 is the version line), length delta {extra}")
            for i, a, b in diff[:12]:
                if i: print(f"    line {i}: cecb-25: {a[:150]}\n    {' '*len(str(i))}       {other}: {b[:150]}")
    dst = os.path.join(here, 'draft-' + os.path.basename(src))
    open(dst, 'w').write(text)
    print('wrote', os.path.basename(dst))
