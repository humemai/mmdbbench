# extract_names.py REPO OUT.json: SQL function / method names (NAME constants) and their registration kind, from the engine sources
import re, sys, json, glob, os
repo, out = sys.argv[1:3]
src = {}
for p in glob.glob(repo + '/engine/src/main/java/**/*.java', recursive=True):
    src[os.path.basename(p)[:-5]] = open(p).read()
def name_of(cls):
    s = src.get(cls, '')
    m = re.search(r'\bNAME\s*=\s*"([^"]+)"', s)
    return m.group(1) if m else None
res = {}
for f, key in (('function/sql/DefaultSQLFunctionFactory', 'functions'), ('query/sql/method/DefaultSQLMethodFactory', 'methods')):
    s = open(repo + '/engine/src/main/java/com/arcadedb/' + f + '.java').read()
    items = []
    for r in re.findall(r'register\(([^;]*?)\);', s):
        m = re.match(r'\s*(\w+)\.NAME\s*,\s*(.*)$', r, re.S)
        if m:
            cls = m.group(1); kind = 'class' if re.search(r'\.class\s*$', m.group(2).strip()) else 'instance'
            items.append({'name': name_of(cls), 'cls': cls, 'kind': kind})
        else:
            m = re.match(r'\s*"([^"]+)"\s*,\s*(.*)$', r, re.S)
            if m: items.append({'name': m.group(1), 'cls': m.group(2).strip()[:60], 'kind': 'literal'})
    res[key] = items
    print(key, len(items), 'unnamed', [i['cls'] for i in items if not i['name']][:10])
json.dump(res, open(out, 'w'), indent=1)
