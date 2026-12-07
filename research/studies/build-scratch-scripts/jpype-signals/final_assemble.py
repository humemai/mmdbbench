import re, os, subprocess, sys
S = '$BUILD_SCRATCH/jpype-signals'
R = S + '/results'
sys.path.insert(0, S)
import assemble

def rd(n):
    return open('%s/dossier-src/%s' % (S, n)).read()

p3 = rd('dossier-part3.md')
i = p3.index('## 10. ')
sec7, sec10 = p3[:i], p3[i:]
text = '\n'.join([rd('dossier-part0.md'), rd('dossier-part1.md'), rd('dossier-part2.md'), rd('dossier-part4.md'),
                  rd('dossier-part5.md'), sec7, rd('dossier-part-pub.md'), sec10])

def staletest(jdk_files):
    out = []
    for jdk in ('21', '25'):
        f = '%s/staletest300-jdk%s.txt' % (R, jdk)
        if not os.path.exists(f):
            continue
        txt = open(f).read()
        per = {}
        for m in re.finditer(r'^(\w+) run\d+: .*?(\d+) (passed|failed)', txt, re.M):
            per.setdefault(m.group(1), [0, 0])
            per[m.group(1)][0 if m.group(3) == 'passed' else 1] += 1
        out.append('JDK %s: ' % jdk + ', '.join('%s %d passed, %d failed' % (b, per[b][0], per[b][1]) for b in ('master', '1499', 'combined', 'proto2') if b in per))
    return '; '.join(out) + ' (5 runs per build; "1499" is the head of #1499, "combined" is `signals-combined`)' if out else 'not run'

def noraise():
    out = []
    allabort = True
    for jdk in ('21', '25'):
        f = '%s/excnoraise-master-jdk%s.txt' % (R, jdk)
        if os.path.exists(f):
            rcs = re.findall(r' rc=(\d+)', open(f).read())
            out.append('JDK %s: %d runs, exit statuses %s' % (jdk, len(rcs), ','.join(rcs)))
            allabort = allabort and all(r == '134' for r in rcs)
    if not out:
        return ''
    msg = 'Control (`repro_exc.py 15 noraise`: a Python SIGINT handler that returns instead of raising `KeyboardInterrupt`), master: ' + '; '.join(out) + '.'
    if allabort:
        msg += (' It still aborts, so the abort does not need a `KeyboardInterrupt` to be raised inside the conversion, which was my first guess. What is left is the Java interrupt flag that the handler sets on the main thread: a Java call made while the exception is converted (any call with an interruptible wait inside, as `clearInterrupt` itself does with `Thread.sleep(1)`) can throw `InterruptedException` in the middle of the conversion. I did not test that.')
    ns = []
    for jdk in ('21', '25'):
        f = '%s/excnosignal-master-jdk%s.txt' % (R, jdk)
        if os.path.exists(f):
            t = open(f).read()
            ns.append('JDK %s exit statuses %s' % (jdk, ','.join(re.findall(r' rc=(\d+)', t))))
    if ns:
        msg += ' Control without any signal (`nosignal`, same loop, 15 s each): ' + '; '.join(ns) + '.'
    return msg

def master_stale():
    out = []
    for jdk in ('21', '25'):
        sm = assemble.stale_sum('%s/stale2-javaloop-master-jdk%s.txt' % (R, jdk))
        if not sm:
            continue
        o, crashed = sm
        out.append('JDK %s: %d of %d idle and %d of %d loaded trials' % (jdk, o['idle'][4], o['idle'][1], o['loaded'][4], o['loaded'][1]))
    return '; '.join(out) + ' in the `javaloop` pattern'
text = text.replace('@@MASTER_STALE@@', master_stale())

gil_verdict = ('The GIL table settles it: with the main thread inside one long C call that holds the GIL, A stops the process (5 of 5 on both JDKs, exit 143 after 0.36 s) and B does not (5 of 5 still running at 10 s), because B needs the GIL on the signal thread to decide, and an unanswered SIGTERM is the complaint that started this.')
text = text.replace('@@GIL_VERDICT@@', gil_verdict)
text = text.replace('@@STALETEST@@', staletest(None))
text = text.replace('@@NORAISE@@', noraise())
tmp = S + '/DOSSIER.tmp.md'
open(tmp, 'w').write(text)
subprocess.check_call([sys.executable, S + '/assemble.py', tmp, S + '/DOSSIER.md'])
left = re.findall(r'@@\w+@@', open(S + '/DOSSIER.md').read())
print('unreplaced markers:', left)
