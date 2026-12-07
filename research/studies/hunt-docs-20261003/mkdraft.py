#!/usr/bin/env python3
"""Build draft-N-slug.md files from specs (see specs.py)."""
import os, re, subprocess, sys, html
HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
DOCS_SHA = '39c3681e14829c677128de3a7530ff6f211123ee'
ENG_SHA = 'b22b5e99547576dc8ce804d22fe9cdca4573cf29'
DOCS_WT = os.path.expanduser('~/build-scratch/arcadedb-docs-wt')
ENG_REPO = os.path.expanduser('~/repos/humemai/arcadedb-embedded-python')
assert subprocess.check_output(['git', '-C', DOCS_WT, 'rev-parse', 'HEAD']).decode().strip() == DOCS_SHA
_doc_cache = {}
def docfile(path):
    if path not in _doc_cache:
        _doc_cache[path] = subprocess.check_output(['git', '-C', DOCS_WT, 'show', '%s:src/main/asciidoc/%s' % (DOCS_SHA, path)]).decode().split('\n')
    return _doc_cache[path]
def dl(path, regex, nth=1):
    """(line number, text, permalink) of the nth line of a docs file that matches regex, verified through git show."""
    hits = [i + 1 for i, l in enumerate(docfile(path)) if re.search(regex, l)]
    assert len(hits) >= nth, (path, regex, hits)
    n = hits[nth - 1]
    return n, docfile(path)[n - 1], 'https://github.com/ArcadeData/arcadedb-docs/blob/%s/src/main/asciidoc/%s#L%d' % (DOCS_SHA, path, n)
def quote(path, regex, count=1, nth=1):
    n, t, url = dl(path, regex, nth)
    lines = [html.unescape(x) for x in docfile(path)[n - 1:n - 1 + count]]
    return n, url, '\n'.join('> ' + l if l.strip() else '>' for l in lines)
_eng_cache = {}
def engfile(path):
    if path not in _eng_cache:
        _eng_cache[path] = subprocess.check_output(['git', '-C', ENG_REPO, 'show', '%s:%s' % (ENG_SHA, path)]).decode().split('\n')
    return _eng_cache[path]
def el(path, regex, nth=1):
    hits = [i + 1 for i, l in enumerate(engfile(path)) if re.search(regex, l)]
    assert len(hits) >= nth, (path, regex, hits)
    n = hits[nth - 1]
    return n, engfile(path)[n - 1], 'https://github.com/ArcadeData/arcadedb/blob/%s/%s#L%d' % (ENG_SHA, path, n)
def repro(name):
    return open('repro/%s.java' % name, encoding='utf-8').read().rstrip('\n')
def norm(path):
    out = []
    lines = open(path, encoding='utf-8').read().split('\n')
    if lines and lines[0].startswith('version'): lines = lines[1:]
    for l in lines:
        l = re.sub(r',"created":(true|false)', '', l)
        out.append(l[:160])
    return out
def output_block(name, lib='b22b', jdk='25', width=230):
    txt = open('out/%s-%s-%s.txt' % (name, lib, jdk), encoding='utf-8').read().rstrip('\n').split('\n')
    return '\n'.join(l if len(l) <= width else l[:width] + ' ...' for l in txt)
BUILDS = [('b22b', '26.10.1-SNAPSHOT at b22b5e99547576dc8ce804d22fe9cdca4573cf29'), ('cecb', '26.10.1-SNAPSHOT at 04bb03ebec07fce19101595d65ca1e3bdf516755'), ('2691', '26.9.1 at 9cea8e848fa57d275b8d614328245508cd76614a')]
def compare(name):
    """Return (identical_labels, differing_labels) against b22b-25 after normalization."""
    base = norm('out/%s-b22b-25.txt' % name)
    same, diff = [], []
    for lib, _ in BUILDS:
        for jdk in ('25', '21'):
            if (lib, jdk) == ('b22b', '25'): continue
            (same if norm('out/%s-%s-%s.txt' % (name, lib, jdk)) == base else diff).append('%s on JDK %s' % ({'b22b': 'b22b5e9954', 'cecb': '04bb03ebec', '2691': '26.9.1'}[lib], jdk))
    return same, diff
def builds_sentence(name):
    same, diff = compare(name)
    s = 'I ran it against the engine jars of three builds, 26.10.1-SNAPSHOT at b22b5e99547576dc8ce804d22fe9cdca4573cf29 (current main), 26.10.1-SNAPSHOT at 04bb03ebec07fce19101595d65ca1e3bdf516755 and the 26.9.1 release (9cea8e848fa57d275b8d614328245508cd76614a), each on Temurin 25.0.4 with -XX:+UseCompactObjectHeaders and on Temurin 21.0.12.'
    if not diff:
        s += ' The output below is from main on JDK 25; the other five runs print the same lines (compared line by line, after removing the created flag that 26.9.1 does not print).'
    else:
        s += ' The output below is from main on JDK 25; the runs that differ from it after removing the created flag are: ' + ', '.join(diff) + ' (listed under the output).'
    return s, same, diff
def diff_lines(name):
    import difflib
    base = norm('out/%s-b22b-25.txt' % name)
    res = []
    for lib, jdk in (('b22b', '21'), ('cecb', '25'), ('cecb', '21'), ('2691', '25'), ('2691', '21')):
        other = norm('out/%s-%s-%s.txt' % (name, lib, jdk))
        if other != base:
            d = [l for l in difflib.unified_diff(base, other, lineterm='', n=0) if not l.startswith(('---', '+++', '@@'))]
            res.append((lib, jdk, d))
    return res
def build(n, slug, title, paras, name, extra_after_output='', evidence_extra='', repro_intro=None):
    """paras: list of strings (markdown, one paragraph each; a paragraph may be a quote block already formed)."""
    sent, same, diff = builds_sentence(name)
    body = ['Title: ' + title, '']
    for p in paras['intro']:
        body += [p, '']
    for p in paras['quotes']:
        body += [p, '']
    body += ['## Repro', '']
    body += [repro_intro or 'One Java file against the engine API (`Database`, `database.command(...)`), no Python, no bindings. Compile it against the engine jars of a build and run it with the database path as the first argument. The block below is the whole file.', '']
    body += ['```java', repro(name), '```', '']
    body += [sent, '']
    body += ['```', output_block(name), '```', '']
    if diff:
        body += ['Lines that differ from the output above (`-` main on JDK 25, `+` the other run):', '']
        for lib, jdk, d in diff_lines(name):
            body += ['%s on JDK %s:' % ({'b22b': 'b22b5e9954', 'cecb': '04bb03ebec', '2691': '26.9.1'}[lib], jdk), '', '```'] + d + ['```', '']
    if extra_after_output:
        body += [extra_after_output, '']
    for sec in ('cause', 'expected', 'related'):
        if paras.get(sec):
            body += ['## ' + {'cause': 'Cause', 'expected': 'Expected behavior', 'related': 'Related issues'}[sec], '']
            for p in paras[sec]:
                body += [p, '']
    ev = '<!--\nEvidence (local, delete before posting): %s/repro/%s.java, %s/out/%s-{b22b,cecb,2691}-{25,21}.txt, %s/gen.py, %s/dupsearch-{1,2,3,4}.txt%s\nOurs: no published benchmark number depends on this (documentation or syntax surface only).\n-->' % (HERE, name, HERE, name, HERE, HERE, evidence_extra)
    body += [ev, '']
    fn = 'draft-%d-%s.md' % (n, slug)
    txt = '\n'.join(body)
    open(fn, 'w', encoding='utf-8').write(txt)
    return fn
