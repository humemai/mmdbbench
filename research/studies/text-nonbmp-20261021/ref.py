# REMOVE WHEN: the upstream issues drafted from text-nonbmp-20261021 are fixed or declined (drafts in issue-*.md), then delete this folder.
# Oracle for TextNonBmp.java. Strings are sequences of code points (openCypher semantics: size() counts code points, offsets are code points).
#   uv run --no-project python ref.py gen            -> cases.json (strings, queries, parameters, expected values; read by TextNonBmp.java)
#   uv run --no-project python ref.py cmp out/X.txt  -> mismatches per (function, language) for one run
import json, re, sys, unicodedata

S = {  # name -> code points (written as \u escapes so no editor or encoding step can alter them)
 'empty': '', 'ascii': 'hello world', 'latin1': 'café ßaño', 'cjk_bmp': '日本語テキスト',
 'emoji_mid': 'a\U0001F600b', 'emoji_pair': '\U0001F600\U0001F601', 'emoji_one': '\U0001F600', 'emoji_a': '\U0001F601a',
 'zwj_family': '\U0001F468‍\U0001F469‍\U0001F467', 'cjk_ext_b': '\U00020000\U00020001x', 'math_bold': '\U0001D400\U0001D401\U0001D41C',
 'combining_alone': '́', 'e_acute_decomposed': 'éx', 'ae_acute': 'aé', 'flag_nl': '\U0001F1F3\U0001F1F1', 'flag_mid': 'a\U0001F1F3\U0001F1F1b',
 'mixed': 'Aé日\U0001F600\U00020000\U0001D400é\U0001F1F3\U0001F1F1z', 'spaces_ascii': '  a\U0001F600  ', 'spaces_ideographic': '　\U0001F600　',
 'deseret_lower': 'x\U00010428\U00010429ß', 'deseret_upper': '\U00010400a', 'adlam_lower': '\U0001E922b', 'delim_mid': 'a\U0001F600b\U0001F600c',
 'delim_edges': '\U0001F600a\U0001F600', 'delim_trailing': 'a\U0001F600', 'bmp_ffff_end': 'a' + chr(0xFFFF), 'bmp_ffff_mid': 'a' + chr(0xFFFF) + 'b', 'max_cp': chr(0x10FFFF), 'max_cp_mid': 'a' + chr(0x10FFFF) + 'z', 'bmp_d7ff': chr(0xD7FF), 'ab': 'ab', 'bmp_high_ff71': 'ｱ', 'bmp_pua_e000': '', 'bmp_fffd': '�',
}
NAMES = list(S); STRS = [S[n] for n in NAMES]
assert len(set(STRS)) == len(STRS)

def twin_cp(c):  # BMP twin of a code point: same category/case behaviour where the functions care, so a BMP-only run is the oracle
    if c < 0x10000: return c
    if 0x10400 <= c <= 0x10427: return 0x400 + c - 0x10400               # Deseret capital -> Cyrillic capital
    if 0x10428 <= c <= 0x1044f: return ord(chr(0x400 + c - 0x10428).lower())  # Deseret small -> its Cyrillic small
    if 0x1E900 <= c <= 0x1E921: return 0x531 + c - 0x1E900              # Adlam capital -> Armenian capital
    if 0x1E922 <= c <= 0x1E943: return 0x561 + c - 0x1E922              # Adlam small -> Armenian small
    if 0x20000 <= c <= 0x2A6DF: return 0x4E00 + (c - 0x20000)          # CJK Ext B -> CJK unified
    return PUA.setdefault(c, 0xF000 + len(PUA))
PUA = {}
def twin(s): return ''.join(chr(twin_cp(ord(c))) for c in s)
def untwin_map():
    m = {}
    for s in STRS + EXTRA:
        for c in s:
            t = twin_cp(ord(c))
            assert m.get(t, ord(c)) == ord(c), 'twin not injective'
            m[t] = ord(c)
    for lo, hi, base in ((0x10400, 0x10427, 0x400), (0x1E900, 0x1E921, 0x531)):
        for c in range(lo, hi + 1): m[twin_cp(c)] = c
    for c in range(0x10428, 0x1044f + 1): m[twin_cp(c)] = c
    for c in range(0x1E922, 0x1E943 + 1): m[twin_cp(c)] = c
    return m
EXTRA = []

def tag(x):
    if isinstance(x, str): return {'s': [ord(c) for c in x]}
    if isinstance(x, list): return [tag(i) for i in x]
    return x

JWS = set(range(9, 14)) | set(range(0x1c, 0x21)) | {0x1680, 0x2000, 0x2001, 0x2002, 0x2003, 0x2004, 0x2005, 0x2006, 0x2008, 0x2009, 0x200a, 0x2028, 0x2029, 0x205f, 0x3000}
def strip_set(s, st, lead, trail):
    a, b = 0, len(s)
    while lead and a < b and ord(s[a]) in st: a += 1
    while trail and b > a and ord(s[b - 1]) in st: b -= 1
    return s[a:b]
def simple_up(c): u = c.upper(); return u if len(u) == 1 else c
def simple_low(c): u = c.lower(); return u if len(u) == 1 else c
def sub(s, a, n=None): return s[a:] if n is None else s[a:a + n]
def right(s, a): return '' if a <= 0 else (s if a >= len(s) else s[len(s) - a:])
def lev(a, b):
    p = list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        c = [i] + [0] * len(b)
        for j in range(1, len(b) + 1): c[j] = min(p[j] + 1, c[j - 1] + 1, p[j - 1] + (a[i - 1] != b[j - 1]))
        p = c
    return p[-1]
def like(s, a):
    p = a
    return re.fullmatch(''.join('.*' if c == '%' else '.' if c == '?' else re.escape(c) for c in p), s, re.S) is not None
def split_neo(s, d):
    if d == '': return list(s)
    return s.split(d)

OPS = []  # (fn, langs, template, argsets, ref or None, twin(bool), kind) ; template placeholders {S} {a} {b}
def op(fn, langs, tmpl, args, ref=None, tw=False): OPS.append((fn, langs, tmpl, args or [{}], ref, tw))
A = lambda *vals: [{'a': v} for v in vals]
AB = lambda *vals: [{'a': a, 'b': b} for a, b in vals]
N4 = A(0, 1, 2, 3)
SETS = ['\U0001F600', 'a', ' ', '\U0001F601']
PROBE = ['\U0001F600', chr(0x301), 'a', 'b', 'e' + chr(0x301), '']
LONE = ['\ud83d', '\ude00']
RX = ['.', '..', '...', '.*', '.*\U0001F600.*', '[\U0001F600]', '[^a]', '..*', '.́']
# ---- openCypher
op('size', ['cypher'], 'size({S})', None, lambda s: len(s))
op('char_length', ['cypher'], 'char_length({S})', None, lambda s: len(s))
op('substring(start)', ['cypher'], 'substring({S}, {a})', N4, lambda s, a: sub(s, a))
op('substring(start,len)', ['cypher'], 'substring({S}, {a}, {b})', AB(*[(a, b) for a in (0, 1, 2) for b in (0, 1, 2, 3)]), lambda s, a, b: sub(s, a, b))
op('left', ['cypher'], 'left({S}, {a})', N4, lambda s, a: s[:a])
op('right', ['cypher'], 'right({S}, {a})', N4, right)
op('reverse', ['cypher'], 'reverse({S})', None, lambda s: s[::-1])
op('toUpper', ['cypher'], 'toUpper({S})', None, lambda s: s.upper())
op('toLower', ['cypher'], 'toLower({S})', None, lambda s: s.lower())
op('trim', ['cypher'], 'trim({S})', None, lambda s: strip_set(s, JWS, 1, 1))
op('ltrim', ['cypher'], 'ltrim({S})', None, lambda s: strip_set(s, JWS, 1, 0))
op('rtrim', ['cypher'], 'rtrim({S})', None, lambda s: strip_set(s, JWS, 0, 1))
op('ltrim(chars)', ['cypher'], 'ltrim({S}, {a})', A(*SETS), lambda s, a: strip_set(s, {ord(c) for c in a}, 1, 0))
op('rtrim(chars)', ['cypher'], 'rtrim({S}, {a})', A(*SETS), lambda s, a: strip_set(s, {ord(c) for c in a}, 0, 1))
op('split', ['cypher'], 'split({S}, {a})', A('\U0001F600', 'a', 'b', ''), lambda s, a: split_neo(s, a))
op('replace', ['cypher'], 'replace({S}, {a}, {b})', AB(('\U0001F600', 'X'), ('\U0001F600', '\U0001F642'), ('é', 'E'), ('a', '\U0001F600'), ('́', ''), ('', '-')), lambda s, a, b: s.replace(a, b))
op('CONTAINS', ['cypher'], '{S} CONTAINS {a}', A(*PROBE), lambda s, a: a in s)
op('STARTS WITH', ['cypher'], '{S} STARTS WITH {a}', A(*PROBE), lambda s, a: s.startswith(a))
op('ENDS WITH', ['cypher'], '{S} ENDS WITH {a}', A(*PROBE), lambda s, a: s.endswith(a))
for nm in ('CONTAINS', 'STARTS WITH', 'ENDS WITH'):
    op('probe lone surrogate ' + nm, ['cypher'], '{S} ' + nm + ' {a}', A(*LONE), None)
op('=~', ['cypher'], '{S} =~ {a}', A(*RX), lambda s, a: re.fullmatch(a, s, re.S) is not None)
op('normalize', ['cypher'], 'normalize({S})', None, lambda s: unicodedata.normalize('NFC', s))
op('isNormalized', ['cypher'], 'isNormalized({S})', None, lambda s: unicodedata.is_normalized('NFC', s))
# ---- text.* (registered for openCypher and callable from SQL)
B = ['cypher', 'sql']
op('text.charAt', B, 'text.charAt({S}, {a})', N4, lambda s, a: s[a] if a < len(s) else None)
op('text.indexOf', B, 'text.indexOf({S}, {a})', A('\U0001F600', 'b', '́', 'x', 'é'), lambda s, a: s.find(a))
op('text.indexOf(start)', B, 'text.indexOf({S}, {a}, {b})', AB(('b', 1), ('b', 2), ('\U0001F600', 1), ('\U0001F600', 2), ('a', 1)), lambda s, a, b: s.find(a, b))
op('text.lpad', B, 'text.lpad({S}, {a}, {b})', AB((3, '.'), (5, '.'), (5, '\U0001F600')), lambda s, a, b: s if len(s) >= a else b[0] * (a - len(s)) + s)
op('text.rpad', B, 'text.rpad({S}, {a}, {b})', AB((3, '.'), (5, '.'), (5, '\U0001F600')), lambda s, a, b: s if len(s) >= a else s + b[0] * (a - len(s)))
op('text.code', B, 'text.code({S})', None, lambda s: ord(s[0]) if s else None)
op('text.byteCount', B, 'text.byteCount({S})', None, lambda s: len(s.encode('utf-8')))
op('text.split', B, 'text.split({S}, {a})', A('\U0001F600', 'a', 'b', ''), lambda s, a: split_neo(s, a))
op('text.replace', B, 'text.replace({S}, {a}, {b})', AB(('\U0001F600', 'X'), ('\U0001F600', '\U0001F642'), ('é', 'E'), ('', '-')), lambda s, a, b: s.replace(a, b))
op('text.regexReplace', B, 'text.regexReplace({S}, {a}, {b})', AB(('.', 'x'), ('\U0001F600', 'X'), ('..', 'y')), lambda s, a, b: re.sub(a, b, s, flags=re.S))
op('text.capitalize', B, 'text.capitalize({S})', None, lambda s: (simple_up(s[0]) + s[1:]) if s else s)
op('text.decapitalize', B, 'text.decapitalize({S})', None, lambda s: (simple_low(s[0]) + s[1:]) if s else s)
for f in ['capitalizeAll', 'decapitalizeAll', 'camelCase', 'snakeCase', 'upperCamelCase', 'slug']:
    op('text.' + f, B, 'text.%s({S})' % f, None, None, True)
op('text.hexValue', B, 'text.hexValue({S})', None, None)
op('text.format', B, "text.format('[%5s]', {S})", None, lambda s: '[' + ' ' * max(0, 5 - len(s)) + s + ']')
# ---- SQL methods and operators
op('length()', ['sql'], '{S}.length()', None, lambda s: len(s))
op('size()', ['sql'], '{S}.size()', None, lambda s: len(s))
op('subString(from)', ['sql'], '{S}.subString({a})', N4, lambda s, a: sub(s, a))
op('subString(from,to)', ['sql'], '{S}.subString({a}, {b})', AB(*[(a, b) for a in (0, 1, 2) for b in (1, 2, 3, 4)]), lambda s, a, b: s[a:b] if b > a else '')
op('left()', ['sql'], '{S}.left({a})', N4, lambda s, a: s[:a])
op('right()', ['sql'], '{S}.right({a})', N4, right)
op('toUpperCase()', ['sql'], '{S}.toUpperCase()', None, lambda s: s.upper())
op('toLowerCase()', ['sql'], '{S}.toLowerCase()', None, lambda s: s.lower())
op('trim()', ['sql'], '{S}.trim()', None, lambda s: strip_set(s, set(range(0x21)), 1, 1))
op('indexOf()', ['sql'], '{S}.indexOf({a})', A('\U0001F600', 'b', '́', 'x', 'é'), lambda s, a: s.find(a))
op('indexOf(from)', ['sql'], '{S}.indexOf({a}, {b})', AB(('b', 1), ('b', 2), ('\U0001F600', 1), ('\U0001F600', 2)), lambda s, a, b: s.find(a, b))
op('lastIndexOf()', ['sql'], '{S}.lastIndexOf({a})', A('\U0001F600', 'b', 'a', 'x'), lambda s, a: s.rfind(a))
op('charAt()', ['sql'], '{S}.charAt({a})', N4, lambda s, a: s[a] if a < len(s) else None)
op('replace()', ['sql'], '{S}.replace({a}, {b})', AB(('\U0001F600', 'X'), ('\U0001F600', '\U0001F642'), ('é', 'E'), ('a', '\U0001F600'), ('', '-')), lambda s, a, b: s.replace(a, b))
op('split()', ['sql'], '{S}.split({a})', A('\U0001F600', 'a', 'b', ''), lambda s, a: split_neo(s, a))
op('normalize()', ['sql'], '{S}.normalize()', None, lambda s: unicodedata.normalize('NFD', s))
op('capitalize()', ['sql'], '{S}.capitalize()', None, lambda s: re.sub(r'\b(.)(.*?)\b', lambda m: m[1].upper() + m[2], s, flags=re.S))
op('trimPrefix()', ['sql'], '{S}.trimPrefix({a})', A('\U0001F600', 'a'), lambda s, a: s.removeprefix(a))
op('trimSuffix()', ['sql'], '{S}.trimSuffix({a})', A('\U0001F600', 'b'), lambda s, a: s.removesuffix(a))
op('format()', ['sql'], "format('[%5s]', {S})", None, lambda s: '[' + ' ' * max(0, 5 - len(s)) + s + ']')
op('LIKE', ['sql'], '({S} LIKE {a})', A('?', '??', '???', '%', '?%', '%' + chr(0x1F600) + '%', chr(0x1F600) + '?', '?' + chr(0x1F600), 'a?b', '?' + chr(0x301), '_', 'a_b'), like)
op('MATCHES', ['sql'], '({S} MATCHES {a})', A(*RX), lambda s, a: re.fullmatch(a, s, re.S) is not None)
op('CONTAINSTEXT', ['sql'], '({S} CONTAINSTEXT {a})', A(*PROBE[:5]), lambda s, a: a in s)
# pair functions (distance/similarity): twin oracle, plus direct for hamming/levenshtein
PAIRS = [('a\U0001F600b', 'a\U0001F601b'), ('\U0001F600\U0001F601', '\U0001F601\U0001F600'), ('\U00020000\U00020001x', '\U00020000y'), ('é', 'é'), ('\U0001F468‍\U0001F469', '\U0001F468‍\U0001F467'), ('\U0001D400\U0001D401', '\U0001D400\U0001D41C'), ('\U00010428b', '\U00010400b')]
EXTRA += [x for p in PAIRS for x in p]
def hamming(a, b): return None if len(a) != len(b) else sum(x != y for x, y in zip(a, b))

cases = []
def add(**k): k['id'] = len(cases); cases.append(k); return k['id']
def build(lang, mode, tmpl, ext, s, sid):
    e = tmpl
    for k, v in ext.items(): e = e.replace('{' + k + '}', '$' + k if lang == 'cypher' else ':' + k)
    lit = "'" + s.replace('\\', '\\\\').replace("'", "\\'") + "'"
    ref = {'param': '$s' if lang == 'cypher' else ':s', 'prop': 'n.s' if lang == 'cypher' else 's', 'lit': lit}[mode]
    e = e.replace('{S}', ref)
    if lang == 'cypher': q = {'param': 'RETURN %s AS v', 'prop': 'MATCH (n:T {id:$sid}) RETURN %s AS v', 'lit': 'RETURN %s AS v'}[mode] % e
    else: q = {'param': 'SELECT %s AS v', 'prop': 'SELECT %s AS v FROM T WHERE id = :sid', 'lit': 'SELECT %s AS v'}[mode] % e
    p = dict(ext)
    if mode == 'param': p['s'] = s
    if mode == 'prop': p['sid'] = sid
    return q, p

def gen():
    for fn, langs, tmpl, args, ref, tw in OPS:
        for lang in langs:
            for sid, s in enumerate(STRS):
                for ext in args:
                    for mode in ('param', 'prop', 'lit'):
                        q, p = build(lang, mode, tmpl, ext, s, sid)
                        exp = tag(ref(s, **ext)) if ref else None
                        c = dict(fn=fn, lang=lang, mode=mode, q=q, params=p, sid=sid, ext=ext, exp=exp, has_exp=ref is not None)
                        if tw and mode == 'param' and not any(0x1D400 <= ord(ch) <= 0x1D7FF for ch in s):
                            tq, tp = build(lang, mode, tmpl, ext, twin(s), sid)
                            c['twin'] = add(fn=fn + ' [twin]', lang=lang, mode=mode, q=tq, params=tp, sid=sid, ext=ext, exp=None, has_exp=False)
                        add(**c)
    for fn, f, d in [('text.hammingDistance', 'hammingDistance', hamming), ('text.levenshteinDistance', 'levenshteinDistance', lev), ('text.levenshteinSimilarity', 'levenshteinSimilarity', None), ('text.sorensenDiceSimilarity', 'sorensenDiceSimilarity', None), ('text.jaroWinklerDistance', 'jaroWinklerDistance', None)]:
        for lang in B:
            for a, b in PAIRS:
                ph = ('$a', '$b') if lang == 'cypher' else (':a', ':b')
                q = ('RETURN text.%s(%s, %s) AS v' if lang == 'cypher' else 'SELECT text.%s(%s, %s) AS v') % ((f,) + ph)
                tid = add(fn=fn + ' [twin]', lang=lang, mode='param', q=q, params={'a': twin(a), 'b': twin(b)}, sid=-1, ext={}, exp=None, has_exp=False)
                add(fn=fn, lang=lang, mode='param', q=q, params={'a': a, 'b': b}, sid=-1, ext={'a': a, 'b': b}, exp=tag(d(a, b)) if d else None, has_exp=d is not None, twin=tid)
    # ordering, comparison, aggregates, index paths: type T has no index on s, type U has one; ids are positions in STRS
    order = sorted(range(len(STRS)), key=lambda i: [ord(c) for c in STRS[i]])
    for T in ('T', 'U'):
        for lang in B:
            for d in ('ASC', 'DESC'):
                ids = order if d == 'ASC' else order[::-1]
                q = ('MATCH (n:%s) RETURN n.id AS v ORDER BY n.s %s' if lang == 'cypher' else 'SELECT id AS v FROM %s ORDER BY s %s') % (T, d)
                add(fn='ORDER BY ' + d + ' on ' + T, lang=lang, mode='prop', q=q, params={}, sid=-1, ext={}, exp=ids, has_exp=True, rows=True)
            for agg in ('min', 'max'):
                q = ('MATCH (n:%s) RETURN %s(n.s) AS v' if lang == 'cypher' else 'SELECT %s(s) AS v FROM %s') % ((T, agg) if lang == 'cypher' else (agg, T))
                add(fn=agg + ' on ' + T, lang=lang, mode='prop', q=q, params={}, sid=-1, ext={}, exp=tag(STRS[order[0] if agg == 'min' else order[-1]]), has_exp=True)
            for opr, cmp in (('>', lambda x, y: x > y), ('<', lambda x, y: x < y), ('>=', lambda x, y: x >= y), ('=', lambda x, y: x == y)):
                for a in (chr(0xFF71), chr(0x1F600), 'a', chr(0x20000), chr(0xE000), chr(0xFFFD), 'a' + chr(0xFFFF), chr(0x10FFFF), chr(0xD7FF)):
                    ids = sorted(i for i in range(len(STRS)) if cmp([ord(c) for c in STRS[i]], [ord(c) for c in a]))
                    q = ('MATCH (n:%s) WHERE n.s %s $a RETURN n.id AS v ORDER BY v' if lang == 'cypher' else 'SELECT id AS v FROM %s WHERE s %s :a ORDER BY id') % (T, opr)
                    add(fn='WHERE s %s a on %s' % (opr, T), lang=lang, mode='param', q=q, params={'a': a}, sid=-1, ext={'a': a}, exp=ids, has_exp=True, rows=True)
    PRE = [chr(0x1F600), 'a', chr(0x1F60), chr(0xFFFF), 'a' + chr(0xFFFF), 'a' + chr(0x10FFFF), chr(0x10FFFF), chr(0xD7FF), chr(0xE000), chr(0xFF71), chr(0x20000), chr(0x1D400), 'e' + chr(0x301), chr(0x301), '']
    for T in ('T', 'U'):
        for lang in B:
            for a in PRE:
                ids = [i for i in range(len(STRS)) if STRS[i].startswith(a)]
                q = ('MATCH (n:%s) WHERE n.s STARTS WITH $a RETURN n.id AS v ORDER BY v' if lang == 'cypher' else 'SELECT id AS v FROM %s WHERE s LIKE (:a + "%%") ORDER BY id') % T
                add(fn='prefix scan on ' + T, lang=lang, mode='param', q=q, params={'a': a}, sid=-1, ext={'a': a}, exp=ids, has_exp=True, rows=True)
    um = untwin_map(); json.dump(dict(strings=STRS, names=NAMES, untwin={str(k): v for k, v in um.items()}, cases=cases), open('cases.json', 'w'), ensure_ascii=True)
    print(len(cases), 'cases', len(STRS), 'strings')

def untag(v, m):
    if isinstance(v, dict) and 's' in v: return {'s': [m.get(c, c) for c in v['s']]}
    if isinstance(v, list): return [untag(i, m) for i in v]
    return v
def txt(v):
    if isinstance(v, dict) and 's' in v: return repr(''.join(chr(c) for c in v['s'])) if all(c < 0xD800 or c > 0xDFFF for c in v['s']) else 'LONE-SURROGATE:' + ' '.join('%X' % c for c in v['s'])
    if isinstance(v, list): return '[' + ', '.join(txt(i) for i in v) + ']'
    return json.dumps(v)
def load(path):
    out = {}; hdr = ''
    for l in open(path, encoding='utf-8'):
        if l.startswith('RESULT engine'): hdr = l.strip()
        elif l.startswith('RESULT '):
            _, i, js = l.rstrip('\n').split(' ', 2); out[int(i)] = json.loads(js)
    return hdr, out
def iserr(x): return isinstance(x, dict) and 'err' in x
def cmp(path, show=3, only=None):
    d = json.load(open('cases.json')); cs = d['cases']; hdr, res = load(path)
    m = {int(k): v for k, v in d['untwin'].items()}; bad = {}; tot = {}
    for c in cs:
        if not (c['has_exp'] or 'twin' in c): continue
        got = res.get(c['id'], {'err': 'missing'})
        if 'twin' in c and not c['has_exp'] or ('twin' in c and c['exp'] is None):
            tg = res.get(c['twin'], {'err': 'missing'})
            exp = untag(tg, m) if not iserr(tg) else tg
            if iserr(tg) and iserr(got): continue
        else: exp = c['exp']
        key = (c['fn'], c['lang']); tot[key] = tot.get(key, 0) + 1
        if got != exp and not (iserr(got) and iserr(exp)):
            bad.setdefault(key, []).append((c, exp, got))
    print(hdr); n = 0
    if only:
        for (fn, lang), L in sorted(bad.items()):
            if fn == only:
                for c, e, g in L:
                    if c['mode'] == 'param': print(lang, NAMES[c['sid']] if c['sid'] >= 0 else '', json.dumps(c['ext'], ensure_ascii=False)[:60], '| exp', txt(e)[:50], '| got', txt(g)[:60] if not iserr(g) else g['err'][:60])
        return
    for (fn, lang), L in sorted(bad.items()):
        modes = sorted({c['mode'] for c, _, _ in L}); n += len(L)
        print('%-28s %-6s %3d/%-3d modes=%s' % (fn, lang, len(L), tot[(fn, lang)], ','.join(modes)))
        for c, e, g in L[:show]:
            print('     %-5s %s %s\n        expected %s\n        got      %s' % (c['mode'], NAMES[c['sid']] if c['sid'] >= 0 else '', json.dumps(c['ext'], ensure_ascii=True)[:80], txt(e), txt(g) if not iserr(g) else g['err'][:120]))
    print('TOTAL mismatches', n, 'of', sum(tot.values()))
if __name__ == '__main__':
    if sys.argv[1] == 'gen': gen()
    else: cmp(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 3, sys.argv[4] if len(sys.argv) > 4 else None)
