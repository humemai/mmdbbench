#!/usr/bin/env python3
"""extract_seeds.py: pull SQL / Cypher statements out of the engine tests, the TCK features and the docs into seeds/*.jsonl."""
import re, os, json, sys, glob
ROOT = os.path.expanduser('~/repos/humemai/arcadedb-embedded-python')
DOCS = os.path.expanduser('~/build-scratch/arcadedb-docs')
OUT = os.path.dirname(os.path.abspath(__file__)) + '/seeds'

ESC = {'n': '\n', 't': '\t', 'r': '\r', 'b': '\b', 'f': '\f', '"': '"', "'": "'", '\\': '\\', 's': ' ', '0': '\0'}

def unescape(s):
    out = []; i = 0
    while i < len(s):
        c = s[i]
        if c == '\\' and i + 1 < len(s):
            n = s[i + 1]
            if n == 'u':
                m = re.match(r'u+([0-9a-fA-F]{4})', s[i + 1:])
                if m: out.append(chr(int(m.group(1), 16))); i += 1 + m.end(); continue
            if n in ESC: out.append(ESC[n]); i += 2; continue
            if n == '\n': i += 2; continue
        out.append(c); i += 1
    return ''.join(out)

def dedent_block(s):
    lines = s.split('\n')
    if lines and lines[0].strip() == '': lines = lines[1:]
    ind = min((len(l) - len(l.lstrip()) for l in lines if l.strip()), default=0)
    return '\n'.join(l[ind:].rstrip() for l in lines)

def parse_expr(src, i):
    """Parse a '+'-joined chain of Java string literals starting at src[i]. Return (string, end) or None if a non-literal part appears."""
    parts = []; n = len(src)
    while True:
        while i < n and src[i] in ' \t\r\n': i += 1
        if src.startswith('"""', i):
            j = i + 3
            while True:
                k = src.find('"""', j)
                if k < 0: return None
                if src[k - 1] == '\\': j = k + 1; continue
                break
            parts.append(unescape(dedent_block(src[i + 3:k]))); i = k + 3
        elif i < n and src[i] == '"':
            j = i + 1
            while j < n and src[j] != '"':
                j += 2 if src[j] == '\\' else 1
            if j >= n: return None
            parts.append(unescape(src[i + 1:j])); i = j + 1
        else:
            return None
        k = i
        while k < n and src[k] in ' \t\r\n': k += 1
        if k < n and src[k] == '+':
            i = k + 1; continue
        # terminator must be , or ) or ;
        if k < n and src[k] in ',);': return ''.join(parts), k
        return None

LANG = {'sql': 'sql', 'SQL': 'sql', 'opencypher': 'cypher', 'cypher': 'cypher', 'sqlscript': 'sqlscript'}
call_re = re.compile(r'\b(?:query|command|execute|prepare|explain|profile|check\w*|run\w*|exec\w*|sql|cypher)\s*\(\s*"(sql|opencypher|cypher|sqlscript)"\s*,\s*')
parser_re = re.compile(r'\b(checkRightSyntax|checkWrongSyntax|checkSyntax\w*|parse\w*|assertStatement\w*)\s*\(\s*')

def main():
    sql, cy = {}, {}
    for dirpath, _, files in os.walk(ROOT):
        if '/.git' in dirpath or '/.notes' in dirpath or '/node_modules' in dirpath or '/_build' in dirpath: continue
        if not (dirpath.startswith(ROOT + '/engine/src/test') or dirpath.startswith(ROOT + '/server/src/test') or dirpath.startswith(ROOT + '/integration/src/test') or dirpath.startswith(ROOT + '/e2e') or dirpath.startswith(ROOT + '/bolt') or dirpath.startswith(ROOT + '/gremlin')): continue
        for f in files:
            if not f.endswith('.java'): continue
            p = os.path.join(dirpath, f)
            try: src = open(p, encoding='utf-8').read()
            except Exception: continue
            rel = os.path.relpath(p, ROOT)
            for m in call_re.finditer(src):
                r = parse_expr(src, m.end())
                if not r: continue
                q = r[0].strip()
                if not q or len(q) > 4000: continue
                lang = LANG[m.group(1)]
                (cy if lang == 'cypher' else sql).setdefault(q, rel)
            if '/sql/parser/' in p or 'SQLParser' in f or 'ParserTest' in f:
                for m in parser_re.finditer(src):
                    r = parse_expr(src, m.end())
                    if r and r[0].strip() and len(r[0]) < 4000: sql.setdefault(r[0].strip(), rel)
    # TCK
    for p in glob.glob(ROOT + '/engine/src/test/resources/opencypher/**/*.feature', recursive=True):
        t = open(p, encoding='utf-8').read()
        for m in re.finditer(r'(?:executing|running)(?: (?:initial|control))? quer(?:y|ies):\s*\n\s*"""\n(.*?)\n\s*"""', t, re.S):
            q = dedent_block(m.group(1)).strip()
            if q: cy.setdefault(q, os.path.relpath(p, ROOT))
    # docs
    for p in glob.glob(DOCS + '/**/*.adoc', recursive=True):
        t = open(p, encoding='utf-8').read()
        for m in re.finditer(r'\[source,\s*(sql|cypher|opencypher|sqlscript)[^\]]*\]\s*\n-{4,}\n(.*?)\n-{4,}', t, re.S):
            lang = 'cypher' if 'cypher' in m.group(1) else 'sql'
            body = m.group(2)
            for stmt in re.split(r';\s*\n', body):
                q = '\n'.join(l for l in stmt.split('\n') if not l.lstrip().startswith(('//', '#'))).strip().rstrip(';')
                if q and len(q) < 3000: (cy if lang == 'cypher' else sql).setdefault(q, os.path.relpath(p, DOCS))
    os.makedirs(OUT, exist_ok=True)
    for name, d in (('sql', sql), ('cypher', cy)):
        with open(f'{OUT}/{name}.jsonl', 'w', encoding='utf-8') as fh:
            for q, s in d.items(): fh.write(json.dumps({'q': q, 'src': s}, ensure_ascii=False) + '\n')
        print(name, len(d))
main()
