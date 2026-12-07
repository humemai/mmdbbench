import json
s = {'name': 'probe3', 'vertexTypes': ['Person'], 'edgeTypes': ['KNOWS'], 'vertices': [], 'edges': [], 'queries': []}
for i in range(6): s['vertices'].append({'t': 'Person', 'p': {'name': str(i)}})
for a, b, w in [(0,1,1),(1,2,2),(2,5,1),(0,3,5),(3,5,1),(1,4,1),(4,5,7)]:
    s['edges'].append({'t': 'KNOWS', 'a': a, 'b': b, 'p': {'weight': float(w), 'cost': float(w)}})
Q = lambda i, q, lang='sql': s['queries'].append({'id': i, 'q': q, 'lang': lang})
src = "(SELECT FROM Person WHERE name='0')"; dst = "(SELECT FROM Person WHERE name='5')"
for fn, args in (('dijkstra', "'weight', 'OUT'"), ('bellmanFord', "'cost', 'OUT'"), ('astar', "'weight', 'OUT'"), ('shortestPath', "'OUT'")):
    Q(fn + '_subquery', f"SELECT {fn}({src}, {dst}, {args}) AS path")
    Q(fn + '_rid', f"SELECT {fn}(#1:0, #1:5, {args}) AS path")
    Q(fn + '_first', f"SELECT {fn}({src}[0], {dst}[0], {args}) AS path")
    Q(fn + '_let', f"SELECT {fn}($a, $b, {args}) AS path LET $a = (SELECT FROM Person WHERE name='0')[0], $b = (SELECT FROM Person WHERE name='5')[0]")
json.dump([s], open('probe3.json', 'w'))
