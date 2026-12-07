#!/usr/bin/env python3
"""Host side of the crash hunt: run the writer in a container, kill it at a random moment, optionally damage the files,
reopen three times, and check. One database directory per label under ~/build-scratch/hunt-crash/runs/.

  drive.py --label L --workload w1 --flush 1 --jdk 25 --cycles 20 [--kill kill|term|halt] [--inject none|trunc|zero|delwal|zeropage]
           [--recoverkill] [--asyncflush false] [--walfiles N] [--threads 4] [--fresh-every 10] [--seed S] [--lib cecb|oct|2691]
"""
import argparse, glob, json, os, random, re, shutil, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

HOME = os.path.expanduser('~')
BASE = HOME + '/build-scratch/hunt-crash'
WORK = os.path.dirname(os.path.abspath(__file__))
LIBS = {'b22b': HOME + '/build-scratch/hunt-schema/lib-b22b', 'cecb': HOME + '/build-scratch/hunt-schema/lib-cecb', 'oct': HOME + '/build-scratch/hunt-schema/lib-oct',
        '2691': HOME + '/build-scratch/hunt-schema/lib-2691'}
UID, GID = os.getuid(), os.getgid()
CREATED = []


def sh(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def docker_cmd(name, jdk, lib, run, args, jopts, detach, cpus, cls=BASE + '/cls', heap='4g'):
    c = ['docker', 'run', '--name', name, '--user', f'{UID}:{GID}', '--cpuset-cpus', cpus, '-m', '8g', '-e', 'HOME=/w', '-e', 'TZ=UTC',
         '-v', f'{run}:/w', '-v', f'{cls}:/cls:ro', '-v', f'{lib}:/alib:ro', '-w', '/w']
    c += ['-d'] if detach else ['--rm']
    c += [f'eclipse-temurin:{jdk}-jdk', 'java', f'-Xmx{heap}']
    if jdk == '25':
        c += ['-XX:+UseCompactObjectHeaders']
    c += ['--add-modules=jdk.incubator.vector', '--enable-native-access=ALL-UNNAMED'] + jopts + ['-cp', '/alib/*:/cls', 'Hunt'] + args
    return c


def rm(name):
    sh(['docker', 'rm', '-f', name])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--label', required=True)
    ap.add_argument('--workload', default='w1')
    ap.add_argument('--flush', type=int, default=0)
    ap.add_argument('--jdk', default='25')
    ap.add_argument('--lib', default='cecb')
    ap.add_argument('--cycles', type=int, default=10)
    ap.add_argument('--kill', default='kill', choices=['kill', 'term', 'halt', 'none'])
    ap.add_argument('--inject', default='none', choices=['none', 'trunc', 'zero', 'delwal', 'zeropage', 'torn', 'mix'])
    ap.add_argument('--recoverkill', action='store_true')
    ap.add_argument('--asyncflush', default=None)
    ap.add_argument('--walfiles', type=int, default=0)
    ap.add_argument('--threads', type=int, default=4)
    ap.add_argument('--fresh-every', type=int, default=8)
    ap.add_argument('--seed', type=int, default=1)
    ap.add_argument('--dmin', type=float, default=0.3)
    ap.add_argument('--dmax', type=float, default=3.0)
    ap.add_argument('--haltmin', type=int, default=50)
    ap.add_argument('--haltmax', type=int, default=600)
    ap.add_argument('--cpus', default='8-11')
    ap.add_argument('--extra', default='', help='extra JVM options, space separated')
    ap.add_argument('--backup', action='store_true', help='run BACKUP DATABASE in a loop inside the writer and verify the restored backups')
    ap.add_argument('--exportimport', action='store_true', help='after the three reopens, export the recovered database, import it into a new one and compare')
    ap.add_argument('--fix', action='store_true', help='add a fourth reopen that runs CHECK DATABASE FIX RECLAIM UNREFERENCED FILES and re-verifies')
    ap.add_argument('--rkmax', type=float, default=0.15, help='kill the opener up to this many seconds after its recovery starts')
    ap.add_argument('--server', action='store_true', help='run the writer inside an ArcadeDBServer; backups by HTTP trigger backup, restores by HTTP restore backup')
    ap.add_argument('--rkcount', type=int, default=3, help='how many times in a row the reopen is killed inside recovery')
    ap.add_argument('--keep', action='store_true', help='keep every cycle log, not only the unclean ones')
    ap.add_argument('--stop-on-fail', action='store_true')
    ap.add_argument('--outdir', default=WORK + '/out')
    a = ap.parse_args()

    rng = random.Random(a.seed)
    lib = LIBS.get(a.lib, a.lib)
    run = f'{BASE}/runs/{a.label}'
    outdir = f'{a.outdir}/{a.label}'
    os.makedirs(outdir, exist_ok=True)
    jbase = [f'-Darcadedb.txWalFlush={a.flush}', f'-Dhunt.threads={a.threads}'] + a.extra.split()
    if a.backup and not a.server:
        jbase.append('-Darcadedb.server.backupDirectory=/w/backups')
    if a.walfiles:
        jbase.append(f'-Darcadedb.txWalFiles={a.walfiles}')
    if a.asyncflush is not None:
        jbase.append(f'-Dhunt.asyncFlush={a.asyncflush}')
    summary = []
    tag = f'huntcrash-{a.label}'
    shutil.rmtree(run, ignore_errors=True)
    os.makedirs(run + '/ack')
    epoch = 0
    cyc_ok = cyc_bad = 0
    force_fresh = False
    t_start = time.time()

    def jv(extra=()):
        return jbase + list(extra)

    def run_sync(name, args, extra=(), timeout=400):
        CREATED.append(name)
        c = docker_cmd(name, a.jdk, lib, run, args, jv(extra), False, a.cpus)
        t0 = time.time()
        try:
            r = subprocess.run(c, capture_output=True, text=True, timeout=timeout)
            out, rc = r.stdout + r.stderr, r.returncode
        except subprocess.TimeoutExpired as e:
            rm(name)
            out, rc = (e.stdout or b'').decode() if isinstance(e.stdout, bytes) else (e.stdout or ''), 99
            out += '\nDRIVER TIMEOUT'
        return rc, out, time.time() - t0

    try:
        for cyc in range(a.cycles):
            rec = {'cycle': cyc, 'epoch': epoch}
            if cyc % a.fresh_every == 0 or force_fresh:
                force_fresh = False
                shutil.rmtree(run + '/db', ignore_errors=True)
                shutil.rmtree(run + '/ack', ignore_errors=True)
                os.makedirs(run + '/ack')
                rc, out, _ = run_sync(f'{tag}-init', ['init', '/w/db', '/w/ack', a.workload, str(a.seed)])
                if rc != 0:
                    print('INIT FAILED', rc, out[-2000:])
                    open(f'{outdir}/init-fail.log', 'w').write(out)
                    sys.exit(2)
                epoch = 0
                rec['fresh'] = True
                if a.server:
                    shutil.rmtree(run + '/srv', ignore_errors=True)
                    os.makedirs(run + '/srv/databases')
                    os.symlink('../../db', run + '/srv/databases/db')
            epoch += 1
            rec['epoch'] = epoch
            if a.inject in ('torn', 'mix'):
                shutil.rmtree(run + '/db-pre', ignore_errors=True)
                shutil.copytree(run + '/db', run + '/db-pre', ignore=shutil.ignore_patterns('*.wal', 'database.lck'))
            # ---------------------------------------------------------------- writer
            wname = f'{tag}-w'
            CREATED.append(wname)
            rm(wname)
            wj = jv([f'-Dhunt.epoch={epoch}', '-Dhunt.walsizes=true'] + (['-Dhunt.backup=true'] if a.backup else []))
            if a.kill == 'none':
                wj.append('-Dhunt.runSeconds=%d' % max(1, int(rng.uniform(a.dmin, a.dmax))))
            if a.kill == 'halt':
                wj.append(f'-Dhunt.haltAfter={rng.randint(a.haltmin, a.haltmax)}')
            c = docker_cmd(wname, a.jdk, lib, run, ['writeserver' if a.server else 'write', '/w/db', '/w/ack', a.workload, str(a.seed)], wj, True, a.cpus)
            r = sh(c)
            if r.returncode != 0:
                print('WRITER START FAILED', r.stderr)
                sys.exit(2)
            ready = f'{run}/ack/ready-{epoch}'
            t0 = time.time()
            while not os.path.exists(ready):
                st = sh(['docker', 'inspect', '-f', '{{.State.Running}} {{.State.ExitCode}}', wname]).stdout.strip()
                if st.startswith('false') or time.time() - t0 > 180:
                    break
                time.sleep(0.05)
            started = os.path.exists(ready)
            delay = rng.uniform(a.dmin, a.dmax)
            rec['delay'] = round(delay, 3)
            kill_t = None
            if a.kill in ('halt', 'none'):
                # self-halting writer: wait for exit
                t1 = time.time()
                while time.time() - t1 < 180:
                    st = sh(['docker', 'inspect', '-f', '{{.State.Running}}', wname]).stdout.strip()
                    if st == 'false':
                        break
                    time.sleep(0.1)
                rec['kill'] = a.kill
            else:
                time.sleep(delay)
                t1 = time.time()
                if a.kill == 'kill':
                    sh(['docker', 'kill', '-s', 'KILL', wname])
                    rec['kill'] = 'KILL'
                else:
                    sh(['docker', 'stop', '-t', '45', wname])
                    kill_t = time.time() - t1
                    rec['kill'] = 'TERM'
                    rec['stop_secs'] = round(kill_t, 2)
            time.sleep(0.15)
            st = sh(['docker', 'inspect', '-f', '{{.State.ExitCode}}', wname]).stdout.strip()
            rec['writer_exit'] = st
            wlog = sh(['docker', 'logs', wname])
            wtxt = wlog.stdout + wlog.stderr
            rm(wname)
            open(f'{outdir}/c{cyc:03d}-writer.log', 'w').write(wtxt)
            rec['writer_started'] = started
            if not started:
                rec['note'] = 'writer never became ready'
            if 'WRITER_ERROR' in wtxt:
                rec['writer_error'] = [l for l in wtxt.splitlines() if 'WRITER_ERROR' in l][:3]
            if 'THREADDUMP' in wtxt:
                rec['shutdown_hang'] = True
            if a.kill == 'term' and kill_t is not None and kill_t >= 40:
                rec['shutdown_hang'] = True
            _w = glob.glob(run + '/db/txlog_*.wal')
            rec['wal_after_kill'] = {'files': len(_w), 'bytes': sum(os.path.getsize(x) for x in _w), 'max_index': max([int(re.search(r'txlog_(\d+)', x).group(1)) for x in _w] or [-1])}
            # ---------------------------------------------------------------- backups taken while the writer ran
            if a.backup:
                rec['backups'] = verify_backups(run, outdir, cyc, epoch, a, lib, rng, run_sync)
                if any(b.get('bad') for b in rec['backups']):
                    rec['backup_bad'] = True
            # ---------------------------------------------------------------- injection
            if a.inject != 'none':
                rec['inject'] = inject(run, a, rng)
            # ---------------------------------------------------------------- kill during recovery
            if a.recoverkill:
              rec['recoverkills'] = []
              for rki in range(a.rkcount):
                  oname = f'{tag}-o'
                  CREATED.append(oname)
                  rm(oname)
                  c = docker_cmd(oname, a.jdk, lib, run, ['open', '/w/db', '/w/ack', a.workload, str(a.seed)], jv(['-Dhunt.holdMs=2000']), False, a.cpus)
                  c = [x for x in c if x != '--rm']
                  import threading
                  lines = []
                  pr = subprocess.Popen(c, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
                  started = threading.Event()
                  completed = threading.Event()
                  def reader():
                      for ln in pr.stdout:
                          lines.append(ln)
                          if 'Started recovery' in ln:
                              started.set()
                          if 'Recovery of database' in ln and 'completed' in ln:
                              completed.set()
                          if ln.startswith('OPENED'):
                              completed.set()
                  th = threading.Thread(target=reader, daemon=True)
                  th.start()
                  got = started.wait(8)
                  d = rng.uniform(0, a.rkmax)
                  time.sleep(d if got else 0)
                  rec['recoverkill_in_recovery'] = bool(got and not completed.is_set())
                  sh(['docker', 'kill', '-s', 'KILL', oname])
                  try:
                      pr.wait(10)
                  except Exception:
                      pass
                  rm(oname)
                  rec['recoverkill_after_start'] = round(d, 3) if got else None
                  rec['recoverkill_saw_recovery'] = bool(got)
                  open(f'{outdir}/c{cyc:03d}-recoverkill{rki}.log', 'w').write(''.join(lines))
                  rec['recoverkills'].append({'in_recovery': rec['recoverkill_in_recovery'], 'after': rec['recoverkill_after_start']})
            # ---------------------------------------------------------------- verify x3
            digs = []
            bad = False
            for vi, what in enumerate(['full', 'digest-halt', 'digest'] + (['fullfix'] if a.fix else [])):
                rc, out, secs = run_sync(f'{tag}-v', ['verify', '/w/db', '/w/ack', a.workload, str(a.seed), what])
                rec[f'v{vi + 1}'] = {'rc': rc, 'secs': round(secs, 1)}
                m = re.search(r'DIGEST (\S+ records=\d+)', out)
                if m:
                    digs.append(m.group(1))
                open(f'{outdir}/c{cyc:03d}-v{vi + 1}.log', 'w').write(out)
                if rc != 0:
                    rec[f'v{vi + 1}']['viol'] = [l for l in out.splitlines() if l.startswith(('VIOLATION', 'OPEN_FAILED', 'WATCHDOG', 'FATAL'))][:6]
                    bad = True
                if vi == 0 and a.kill == 'term' and ('not closed properly' in out or 'Started recovery' in out):
                    rec['unclean_after_sigterm'] = True
                    bad = True
                if vi == 0 and rc in (11, 12, 97):
                    force_fresh = True
                    break
                m2 = re.search(r'W\d+ summary: (.*)', out)
                if vi == 0 and m2:
                    rec['summary'] = m2.group(1)
            if a.exportimport and not bad and a.workload not in ('w4',):
                rc, out, secs = run_sync(f'{tag}-x', ['exportimport', '/w/db', '/w/ack', a.workload, str(a.seed)])
                open(f'{outdir}/c{cyc:03d}-ei.log', 'w').write(out)
                rec['exportimport'] = {'rc': rc, 'secs': round(secs, 1)}
                if rc != 0:
                    rec['exportimport']['viol'] = [l for l in out.splitlines() if l.startswith(('VIOLATION', 'FATAL', 'WATCHDOG'))][:6]
                    bad = True
            if len(digs) >= 3 and len(set(digs[:3])) != 1:
                rec['digest_mismatch'] = digs
                bad = True
            if len(digs) == 2 and digs[0] != digs[1]:
                rec['digest_mismatch'] = digs
                bad = True
            if rec.get('writer_error') or rec.get('shutdown_hang') or rec.get('backup_bad'):
                bad = True
            rec['bad'] = bad
            if bad and a.inject != 'none':
                force_fresh = True  # damage persists: do not let it contaminate the next cycle
            summary.append(rec)
            if a.recoverkill:
                rec['rk_hits'] = sum(1 for x in rec.get('recoverkills', []) if x['in_recovery'])
            line = f"c{cyc:03d} ep{epoch} {rec.get('kill')} d={rec.get('delay')} {'BAD' if bad else 'ok '} {rec.get('summary', '')} {rec.get('inject', '')} {('rk_hits=' + str(rec.get('rk_hits'))) if a.recoverkill else ''}"
            print(line, flush=True)
            if bad:
                cyc_bad += 1
                print('   ', json.dumps({k: v for k, v in rec.items() if k in ('v1', 'v2', 'v3', 'digest_mismatch', 'writer_error', 'shutdown_hang', 'backups', 'exportimport', 'unclean_after_sigterm', 'stop_secs')})[:1400], flush=True)
                # keep the damaged database for inspection (first three only)
                keep = f'{BASE}/runs/{a.label}-bad{cyc_bad}'
                if cyc_bad <= 3:
                    shutil.rmtree(keep, ignore_errors=True)
                    shutil.copytree(run, keep, symlinks=True)
                if a.stop_on_fail:
                    break
            else:
                cyc_ok += 1
                if not a.keep:
                    for f in glob.glob(f'{outdir}/c{cyc:03d}-*.log'):
                        if not f.endswith('v1.log'):
                            os.remove(f)
    finally:
        for n in set(CREATED):
            rm(n)
        json.dump({'args': vars(a), 'cycles': summary, 'ok': cyc_ok, 'bad': cyc_bad, 'secs': round(time.time() - t_start)}, open(f'{outdir}/summary.json', 'w'), indent=1)
    print(f'DONE label={a.label} cycles={a.cycles} ok={cyc_ok} bad={cyc_bad} secs={round(time.time() - t_start)}')


def verify_backups(run, outdir, cyc, epoch, a, lib, rng, run_sync):
    done = []
    fails = []
    p = f'{run}/ack/backup-e{epoch}.log'
    if os.path.exists(p):
        for line in open(p):
            w = line.split()
            if w and w[0] == 'B' and len(w) >= 4:
                done.append((int(w[1]), int(w[2]), w[3]))
            if w and w[0] == 'F':
                fails.append(line.strip())
    res = [{'failed_backup': f} for f in fails[:2]]
    pick = done if len(done) <= 4 else [done[0], done[len(done) // 3], done[2 * len(done) // 3], done[-1]]
    for i, (st, en, f) in enumerate(pick):
        rel = ('srv/backups/db/' if a.server else 'backups/db/') + os.path.basename(f)
        tgt = f'/w/restored-{epoch}-{i}'
        r = {'file': os.path.basename(f)}
        if not os.path.exists(f'{run}/{rel}'):
            r.update(bad=True, note='backup file reported by BACKUP DATABASE does not exist: ' + f)
            res.append(r)
            continue
        if a.server:
            shutil.rmtree(f'{run}/srv-r', ignore_errors=True)
            os.makedirs(f'{run}/srv-r/databases')
            os.symlink('../srv/backups', f'{run}/srv-r/backups')
            rc, out, secs = run_sync(f'huntcrash-{a.label}-r', ['restoreserver', '/w/db-unused', '/w/ack', a.workload, str(a.seed), os.path.basename(f), str(epoch), str(st)], extra=['-Dhunt.srvRoot=/w/srv-r'])
            shutil.rmtree(f'{run}/srv-r', ignore_errors=True)
        else:
            rc, out, secs = run_sync(f'huntcrash-{a.label}-r', ['restoreverify', tgt, '/w/ack', a.workload, str(a.seed), rel, str(epoch), str(st)])
        open(f'{outdir}/c{cyc:03d}-restore{i}.log', 'w').write(out)
        r['rc'] = rc
        if rc != 0:
            r['bad'] = True
            r['viol'] = [l for l in out.splitlines() if l.startswith(('VIOLATION', 'OPEN_FAILED', 'WATCHDOG', 'FATAL'))][:6]
        shutil.rmtree(f'{run}/restored-{epoch}-{i}', ignore_errors=True)
        res.append(r)
    res.append({'backups_total': len(done), 'verified': len(pick)})
    return res


def wal_files(run):
    return sorted(glob.glob(run + '/db/*.wal'), key=lambda f: os.path.getmtime(f))


def durable_sizes(run):
    """Largest size of each WAL file ever observed at an acknowledgement: bytes up to there were written before an ack, so
    under txWalFlush >= 1 they are on disk. Bytes beyond are the in-flight tail only."""
    sz = {}
    for f in glob.glob(run + '/ack/e*-t*.log'):
        for line in open(f):
            if line.startswith('A ') and ' W ' in line:
                for kv in line.split(' W ')[1].split(','):
                    if ':' in kv:
                        n, s = kv.rsplit(':', 1)
                        try:
                            sz[n.strip()] = max(sz.get(n.strip(), 0), int(s))
                        except ValueError:
                            pass
    return sz


def inject(run, a, rng):
    kind = a.inject
    if kind == 'mix':
        kind = rng.choice(['trunc', 'zero', 'delwal', 'torn', 'torn', 'torn'])
    wals = wal_files(run)
    info = {'kind': kind}
    dur = durable_sizes(run)
    strict = a.flush >= 1
    if kind in ('trunc', 'zero'):
        cands = [w for w in wals if os.path.getsize(w) > 0]
        if not cands:
            info['skipped'] = 'no non-empty WAL file'
            return info
        w = cands[-1]
        L = os.path.getsize(w)
        d = dur.get(os.path.basename(w), 0)
        info.update(file=os.path.basename(w), length=L, durable=d)
        room = L - d if strict else L
        if room < 1:
            info['skipped'] = 'no unsynced tail beyond the last acknowledged size'
            return info
        k = rng.randint(1, min(4096, room))
        info['bytes'] = k
        if kind == 'trunc':
            with open(w, 'r+b') as f:
                f.truncate(L - k)
        else:
            with open(w, 'r+b') as f:
                f.seek(L - k)
                f.write(b'\0' * k)
        info['realistic'] = bool(strict) and (L - k) >= d or not strict
        return info
    if kind == 'delwal':
        if not wals:
            info['skipped'] = 'no WAL file'
            return info
        w = wals[-1]
        d = dur.get(os.path.basename(w), 0)
        info.update(file=os.path.basename(w), length=os.path.getsize(w), durable=d)
        if strict and d > 0:
            info['skipped'] = 'the file holds acknowledged commits: deleting it is not a power-loss outcome at txWalFlush>=1'
            return info
        os.remove(w)
        return info
    if kind == 'torn':
        # a page created in this session whose every WAL record is still on disk: tear its flush (the sectors from a random one to the end never reached the disk)
        import walparse
        pages = {}
        for w in wals:
            recs, _, _ = walparse.parse(w)
            for r in recs:
                for (fid, pg, a, b, ver, psz) in r['pages']:
                    pages.setdefault((fid, pg, 0), []).append(ver)
        cands = sorted(pages)
        if not cands:
            info['skipped'] = 'the WAL holds no page'
            return info
        single = [k for k in cands if len(pages[k]) == 1]
        multi = [k for k in cands if len(pages[k]) > 1]
        pool = single if (single and (not multi or rng.random() < 0.6)) else multi
        fid, pg, psz = rng.choice(pool)
        files = [f for f in glob.glob(f'{run}/db/*.{fid}.*.v*.*') if not f.endswith('.wal') and re.search(rf'\.{fid}\.\d+\.v\d+\.\w+$', f)]
        if len(files) != 1:
            info['skipped'] = f'file for fileId {fid} not found ({files})'
            return info
        wal_psz = psz
        psz = int(re.search(rf'\.{fid}\.(\d+)\.v', files[0]).group(1))
        if os.path.getsize(files[0]) < (pg + 1) * psz:
            info['skipped'] = f'file for fileId {fid} not found or too short ({files})'
            return info
        pre = glob.glob(f'{run}/db-pre/{os.path.basename(files[0])}')
        old = b''
        if pre and os.path.getsize(pre[0]) >= (pg + 1) * psz:
            with open(pre[0], 'rb') as fh:
                fh.seek(pg * psz)
                old = fh.read(psz)
        old = old or b'\0' * psz
        sec = rng.randrange(1, psz // 4096) if psz > 4096 else 0
        with open(files[0], 'r+b') as fh:
            fh.seek(pg * psz + sec * 4096)
            fh.write(old[sec * 4096:psz])
        info.update(file=os.path.basename(files[0]), page=pg, page_size=psz, old_from_sector=sec, wal_versions_in_session=len(pages[(fid, pg, wal_psz)]), old_content='pre-epoch copy' if pre else 'zeros', realistic=True,
                    documented_limit=len(pages[(fid, pg, wal_psz)]) > 1)
        return info
    if kind == 'zeropage':
        datas = [f for f in glob.glob(run + '/db/*') if re.search(r'\.(\d+)\.(\d+)\.v\d+\.\w+$', f) and not f.endswith('.wal') and os.path.getsize(f) > 0]
        if not datas:
            info['skipped'] = 'no data file'
            return info
        datas.sort(key=os.path.getmtime)
        f = datas[-1]
        m = re.search(r'\.(\d+)\.(\d+)\.v\d+\.\w+$', f)
        ps = int(m.group(2))
        L = os.path.getsize(f)
        if L < ps:
            info['skipped'] = 'file shorter than a page'
            return info
        info.update(file=os.path.basename(f), page_size=ps, length=L)
        with open(f, 'r+b') as fh:
            fh.seek(L - ps if L % ps == 0 else (L // ps) * ps)
            fh.write(b'\0' * (ps if L % ps == 0 else L - (L // ps) * ps))
        info['realistic'] = 'unknown (depends on whether the WAL still holds the page)'
        return info
    return info


if __name__ == '__main__':
    main()
