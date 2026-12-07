#!/usr/bin/env python3
"""Extract SQL/Cypher/Java code blocks from the ArcadeDB docs. Output: blocks.jsonl and stmts.tsv."""
import os, re, sys, json, base64
ROOT = os.path.expanduser('~/build-scratch/arcadedb-docs-wt/src/main/asciidoc')
PAGES = []
for dp, dn, fn in os.walk(ROOT):
    for f in sorted(fn):
        if f.endswith('.adoc'):
            PAGES.append(os.path.relpath(os.path.join(dp, f), ROOT))
PAGES.sort()
KW0 = re.compile(r'(SELECT|INSERT|UPDATE|DELETE|CREATE|DROP|ALTER|REBUILD|CHECK|MATCH|TRAVERSE|EXPLAIN|PROFILE|MOVE|TRUNCATE|CALL|BEGIN|LET)\\b', re.I)
SRC = re.compile(r'^\[source\s*,?\s*([a-z]*)')
def blocks(path):
    lines = open(os.path.join(ROOT, path), encoding='utf-8').read().split('\n')
    i = 0; out = []
    while i < len(lines):
        m = SRC.match(lines[i])
        if m is None and lines[i].strip() == '----' and (i == 0 or not SRC.match(lines[i-1])) :
            j = i + 1; body = []
            while j < len(lines) and lines[j].strip() != '----':
                body.append(lines[j]); j += 1
            bt = '\n'.join(body)
            if j < len(lines) and (re.search(r'^\s*ArcadeDB>', bt, re.M) or KW0.match(bt.lstrip())) and not bt.lstrip().startswith(('{', '[')):
                out.append(dict(page=path, line=i+2, lang='sql', body=bt, before=[l for l in lines[max(0,i-6):i] if l.strip()], after=lines[j+1:j+14], bare=True))
            i = j + 1; continue
        if m and i + 1 < len(lines) and lines[i+1].strip() in ('----', '....'):
            delim = lines[i+1].strip()
            j = i + 2; body = []
            while j < len(lines) and lines[j].strip() != delim:
                body.append(lines[j]); j += 1
            ctx_before = [l for l in lines[max(0, i-6):i] if l.strip()]
            ctx_after = lines[j+1:j+14]
            out.append(dict(page=path, line=i+3, lang=m.group(1), body='\n'.join(body), before=ctx_before, after=ctx_after))
            i = j + 1
        else:
            i += 1
    return out
def split_sql(body):
    body = '\n'.join(l for l in body.split('\n') if not l.lstrip().startswith('-->'))
    """split into statements: prompts 'ArcadeDB>' start a statement; else split on ; outside quotes."""
    body = re.sub(r'^\s*(ArcadeDB|arcadedb|orientdb|OrientDB)>\s*', lambda m: '\x00', body, flags=re.M)
    if '\x00' in body:
        parts = [p for p in body.split('\x00')]
    else:
        parts = [body]
    res = []
    for p in parts:
        # split on ; outside quotes/comments
        cur = []; q = None; k = 0; depth_comment = False
        while k < len(p):
            c = p[k]
            if q:
                cur.append(c)
                if c == '\\':
                    k += 1
                    if k < len(p): cur.append(p[k])
                elif c == q: q = None
            elif c in '\'"':
                q = c; cur.append(c)
            elif (c == '/' and p[k:k+2] == '//') or (c == '-' and p[k:k+2] == '--'):
                while k < len(p) and p[k] != '\n':
                    cur.append(p[k]); k += 1
                continue
            elif c == ';':
                res.append(''.join(cur)); cur = []
            else:
                cur.append(c)
            k += 1
        res.append(''.join(cur))
    out = []
    for r in res:
        out += kwsplit(r)
    return [s.strip() for s in out if s.strip()]
KW = re.compile(r'^(SELECT|INSERT|UPDATE|DELETE|CREATE|DROP|ALTER|REBUILD|CHECK|MATCH|TRAVERSE|EXPLAIN|PROFILE|MOVE|TRUNCATE|EXPORT|IMPORT|BACKUP|GRANT|REVOKE|CALL|COPY|LET|BEGIN|COMMIT|ROLLBACK|FIND|REFRESH|SHOW|DEFINE)\b', re.I)
def kwsplit(p):
    lines = p.split('\n'); out = []; cur = []; depth = 0; q = None
    for idx, ln in enumerate(lines):
        if depth == 0 and q is None and cur and any(x.strip() for x in cur):
            if re.match(r'^\s*(result|results|output)\s*:', ln, re.I) or re.match(r'^\s*[|+]|^\s*-{5,}', ln):
                break
            if not ln.strip():
                nxt = next((x for x in lines[idx+1:] if x.strip()), None)
                if nxt is not None and not KW.match(nxt) and not nxt.strip().startswith(('//', '--')) and not nxt[0].isspace():
                    break
                if nxt is not None and nxt[0].isspace() and not re.match(r'^\s*(\.|\{|\)|RETURN|FROM|WHERE)', nxt):
                    break
        if depth == 0 and q is None and ln and not ln[0].isspace() and KW.match(ln) and cur and any(x.strip() for x in cur) \
           and not re.search(r'(\bAS|,|\bON|\bFROM|\bAND|\bOR)\s*$', cur[-1].strip() or 'x', re.I):
            out.append('\n'.join(cur)); cur = []
        cur.append(ln)
        k = 0
        while k < len(ln):
            c = ln[k]
            if q:
                if c == '\\': k += 1
                elif c == q: q = None
            elif c in '\'"': q = c
            elif c in '([{': depth += 1
            elif c in ')]}': depth -= 1
            k += 1
        if q and ln.rstrip().endswith('\\') is False and False: q = None
    out.append('\n'.join(cur))
    return out
PLACE = re.compile(r'<[a-zA-Z_|:\- ]+>|\.\.\.|\[,\]|\|\||\[\s*<|<\w+>\*')
def classify(lang, body):
    if lang == 'sql' or lang == 'cypher':
        if re.search(r'<[a-zA-Z_][a-zA-Z_|:\- ]*>', body) and lang == 'sql': return 'syntax'
        if '...' in body: return 'ellipsis'
    return 'ok'
allb = []
for p in PAGES:
    allb += blocks(p)
with open('blocks.jsonl', 'w') as f:
    for b in allb: f.write(json.dumps(b) + '\n')
n = 0
with open('stmts.tsv', 'w') as f:
    for b in allb:
        if b['lang'] not in ('sql', 'cypher'): continue
        kind = classify(b['lang'], b['body'])
        if b['lang'] == 'sql':
            sts = split_sql(b['body'])
            lang = 'sql'
            if len(sts) > 1 and any(re.match(r'(?i)\s*(LET|BEGIN|IF|COMMIT)\b', s) for s in sts):
                lang = 'sqlscript'; sts = [';\n'.join(sts)]
        else:
            sts = [b['body'].strip()]; lang = 'opencypher'
            # cypher: split multiple statements on ';' at line end
            if re.search(r';\s*$', b['body'], re.M):
                sts = [s.strip() for s in re.split(r';\s*(?:\n|$)', b['body']) if s.strip()]
            else:
                sts = [x.strip() for x in re.split(r'\n\s*\n', b['body']) if x.strip()]
            # drop comment-only segments, attach nothing
            sts = [x for x in sts if any(l.strip() and not l.strip().startswith('//') for l in x.split('\n'))]
        for s in sts:
            n += 1
            f.write('\t'.join([b['page'], str(b['line']), lang, kind, base64.b64encode(s.encode()).decode()]) + '\n')
print(len(allb), 'blocks', n, 'statements')
