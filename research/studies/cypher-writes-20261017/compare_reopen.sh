#!/usr/bin/env bash
# REMOVE WHEN: see run-reopen.sh. compare_w.py with the reopened run as "arc" and the same run without REOPEN as both oracles, so CANDIDATE =
# the read-back after a reopen differs from the read-back in the same session.
set -u; cd "$(dirname "$0")"; C=out-reopen/cmp; mkdir -p $C
pair() { # name cases reopened base
  [ -s "$3" ] || return 0
  ln -sf "$PWD/$3" $C/$1.arc.jsonl; ln -sf "$PWD/$4" $C/$1.neo.jsonl; ln -sf "$PWD/$4" $C/$1.lad.jsonl
  echo "$1: $(python3 compare_w.py "$2" $C/$1 2>&1 | head -n 2 | tr '\n' ' ')"
}
for m in tx auto; do for s in w1 min min2; do
  b=out-58e00054b1/$s.arc$([ $m = auto ] && echo auto).jsonl; pair $s-$m out-58e00054b1/$s.jsonl out-reopen/$s.$m.arc.jsonl $b
done; done
pair np-lw out-decl/w1-noprop.jsonl out-reopen/np.lw.arc.jsonl out-decl/np.lw.arc.jsonl
pair np-ulw out-decl/w1-noprop.jsonl out-reopen/np.ulw.arc.jsonl out-decl/np.ulw.arc.jsonl
# the target-side read-back (rels_in) of the declared arms, which compare_w.py does not read: reopened against in-session, per case
python3 - <<'PY'
import json, collections
def ms(v): return sorted(json.dumps(x, sort_keys=True) for x in (v or []))
for k in ('lw', 'ulw'):
    try: R = {r['id']: r for r in map(json.loads, open(f'out-reopen/np.{k}.arc.jsonl'))}
    except FileNotFoundError: continue
    B = {r['id']: r for r in map(json.loads, open(f'out-decl/np.{k}.arc.jsonl'))}
    c = collections.Counter('same' if ms(r.get('rels_in')) == ms(B[i].get('rels_in')) else 'rels_in differs' for i, r in R.items())
    print(f'np-{k} rels_in:', dict(c))
PY
