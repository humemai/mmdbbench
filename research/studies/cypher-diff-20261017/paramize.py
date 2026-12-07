# REMOVE WHEN: the parameter differential (2026-10-20) is read. paramize.py IN.jsonl OUT.jsonl: every string and number literal of each
# query becomes $pN with its value in "params", except where Cypher takes no parameter (variable-length bounds *a..b, LIMIT/SKIP counts) and
# inside identifiers or backtick names. Queries with no literal are written unchanged. Prints how many queries were parameterized.
import json, re, sys
def paramize(q):
    out, params, i, prev = [], {}, 0, ''
    for m in re.finditer(r"`[^`]*`|'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\"|\d+(?:\.\d+)?(?:[eE][+-]?\d+)?|[A-Za-z_][\w]*|\s+|.", q, re.S):
        t = m.group(0); before = q[:m.start()]
        lit = None
        if t[0] in "'\"": lit = bytes(t[1:-1], 'utf-8').decode('unicode_escape') if '\\' in t else t[1:-1]
        elif re.fullmatch(r'\d+(?:\.\d+)?[eE][+-]?\d+|\d+\.\d+', t): lit = float(t)
        elif re.fullmatch(r'\d+', t): lit = int(t)
        if lit is not None and not isinstance(lit, str):
            if re.search(r'(\*|\.\.)\s*$', before) or re.search(r'\b(LIMIT|SKIP)\s*$', before, re.I) or re.search(r'[\w$]$', before): lit = None
            if lit is not None and re.match(r'\s*\.\.', q[m.end():]): lit = None    # *1..2 lower bound
        if lit is None: out.append(t); continue
        k = f'p{len(params)}'; params[k] = lit; out.append('$' + k)
    return ''.join(out), params
n = c = 0
with open(sys.argv[2], 'w') as o:
    for l in open(sys.argv[1]):
        r = json.loads(l); q2, ps = paramize(r['q']); n += 1
        if ps: c += 1; r['q'] = q2; r['params'] = ps; r['q_literal'] = json.loads(l)['q']
        o.write(json.dumps(r) + '\n')
print(f'{c} of {n} queries parameterized')
