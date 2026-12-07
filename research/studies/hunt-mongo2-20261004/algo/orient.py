"""Orientation differential: the same undirected graph stored with three edge orientations must give the same answer from every algorithm whose
documentation treats edges as undirected (or whose direction argument defaults to BOTH)."""
import sys, json, itertools
UE = []
for grp in ([0,1,2,3], [4,5,6,7]): UE += list(itertools.combinations(grp, 2))
UE += [(3,4),(7,8),(8,9),(9,10),(8,10),(10,11)]
W = [((i * 7) % 5) + 1 for i in range(len(UE))]
COMM = [0,0,0,0,1,1,1,1,2,2,2,2,3]
NAMES = ['A','B','C','D','E','F','G','H','I','J','K','L','M']

def orient(kind):
    out = []
    for i, (a, b) in enumerate(UE):
        if kind == 'fwd': out.append((a, b))
        elif kind == 'rev': out.append((b, a))
        else: out.append((a, b) if i % 2 == 0 else (b, a))
    return out

Q = {
 'wcc': "CALL algo.wcc('KNOWS') YIELD node, componentId RETURN node, componentId",
 'kcore': "CALL algo.kcore('KNOWS') YIELD node, coreNumber RETURN node, coreNumber",
 'triangleCount': "CALL algo.triangleCount('KNOWS') YIELD node, triangles, clusteringCoefficient RETURN node, triangles, clusteringCoefficient",
 'articulationPoints': "CALL algo.articulationPoints('KNOWS') YIELD node RETURN node",
 'bridges': "CALL algo.bridges('KNOWS') YIELD source, target RETURN source, target",
 'mst': "CALL algo.mst('weight', 'KNOWS') YIELD source, target, weight, totalWeight RETURN weight, totalWeight",
 'biconnectedComponents': "CALL algo.biconnectedComponents('KNOWS') YIELD node, componentId RETURN node, componentId",
 'localClusteringCoefficient': "CALL algo.localClusteringCoefficient('KNOWS') YIELD node, localClusteringCoefficient RETURN node, localClusteringCoefficient",
 'clique': "CALL algo.clique('KNOWS', 3) YIELD clique, size RETURN clique, size",
 'kTruss': "CALL algo.kTruss('KNOWS', 3) YIELD nodeId, trussNumber RETURN nodeId, trussNumber",
 'bipartite': "CALL algo.bipartite('KNOWS') YIELD node, partition, isBipartite RETURN isBipartite",
 'graphColoring': "CALL algo.graphColoring('KNOWS') YIELD node, color, chromaticNumber RETURN chromaticNumber",
 'densestSubgraph': "CALL algo.densestSubgraph('KNOWS') YIELD node, inDenseSubgraph, density RETURN node, inDenseSubgraph, density",
 'closeness': "CALL algo.closeness('KNOWS', 'BOTH', true) YIELD node, score RETURN node, score",
 'closeness_default': "CALL algo.closeness() YIELD node, score RETURN node, score",
 'harmonic': "CALL algo.harmonic('KNOWS', 'BOTH', true) YIELD node, score RETURN node, score",
 'eccentricity': "CALL algo.eccentricity('KNOWS', 'BOTH') YIELD node, eccentricity, isCenter, isPeripheral RETURN node, eccentricity, isCenter, isPeripheral",
 'degree_both': "CALL algo.degree('KNOWS', 'BOTH') YIELD node, degree, score RETURN node, degree, score",
 'betweenness': "CALL algo.betweenness({normalized: false}) YIELD node, score RETURN node, score",
 'pagerank_both': "CALL algo.pagerank({maxIterations: 100, tolerance: 1e-12}) YIELD node, score RETURN node, score",
 'eigenvector_both': "CALL algo.eigenvector('KNOWS', 'BOTH', 300, 1e-12) YIELD node, score RETURN node, score",
 'louvain': "CALL algo.louvain({maxIterations: 50}) YIELD node, communityId, modularity RETURN node, communityId, modularity",
 'leiden': "CALL algo.leiden('KNOWS', 20, 1.0) YIELD nodeId, community RETURN nodeId, community",
 'labelpropagation': "CALL algo.labelpropagation({maxIterations: 20}) YIELD node, communityId RETURN count(DISTINCT communityId) AS k",
 'modularityScore': "CALL algo.modularityScore('community', 'KNOWS') YIELD modularity, communities, edgeCount RETURN modularity, communities, edgeCount",
 'conductance': "CALL algo.conductance('community', 'KNOWS') YIELD community, conductance, internalEdges, boundaryEdges, nodeCount RETURN community, conductance, internalEdges, boundaryEdges, nodeCount",
 'graphSummary': "CALL algo.graphSummary('KNOWS') YIELD nodeCount, edgeCount, avgDegree, maxDegree, minDegree, density, isolatedNodes, selfLoops RETURN nodeCount, edgeCount, avgDegree, maxDegree, minDegree, density, isolatedNodes, selfLoops",
 'assortativity': "CALL algo.assortativity('KNOWS') YIELD assortativity, edgeCount RETURN assortativity, edgeCount",
 'richClub': "CALL algo.richClub('KNOWS', 1) YIELD degree, richClubCoefficient, nodeCount, edgeCount RETURN degree, richClubCoefficient, nodeCount, edgeCount",
 'hierarchicalClustering': "CALL algo.hierarchicalClustering('KNOWS', 3) YIELD nodeId, cluster RETURN count(DISTINCT cluster) AS k",
 'knn': "CALL algo.knn(2, 'KNOWS', 'BOTH') YIELD node1, node2, similarity RETURN node1, similarity",
 'jaccard': "MATCH (u:Person {name:'A'}) CALL algo.jaccard(u, 'KNOWS', 'BOTH', 0.0) YIELD node1, node2, similarity RETURN node2, similarity",
 'adamicAdar': "MATCH (u:Person {name:'A'}) CALL algo.adamicAdar(u, 'KNOWS', 'BOTH', 0.0) YIELD node1, node2, score RETURN node2, score",
 'commonNeighbors': "MATCH (u:Person {name:'A'}) CALL algo.commonNeighbors(u, 'KNOWS', 'BOTH', 1) YIELD node1, node2, commonNeighbors RETURN node2, commonNeighbors",
 'preferentialAttachment': "MATCH (u:Person {name:'A'}) CALL algo.preferentialAttachment(u, 'KNOWS', 'BOTH') YIELD node1, node2, score RETURN node2, score",
 'resourceAllocation': "MATCH (u:Person {name:'A'}) CALL algo.resourceAllocation(u, 'KNOWS', 'BOTH', 0.0) YIELD node1, node2, score RETURN node2, score",
 'totalNeighbors': "MATCH (a:Person {name:'A'}), (b:Person {name:'E'}) CALL algo.totalNeighbors(a, b, 'KNOWS', 'BOTH') YIELD coefficient RETURN coefficient",
 'allSimplePaths': "MATCH (a:Person {name:'A'}), (b:Person {name:'F'}) CALL algo.allsimplepaths(a, b, 'KNOWS', 5) YIELD path RETURN count(path) AS n",
 'steinerTree': "MATCH (a:Person {name:'A'}), (b:Person {name:'F'}), (c:Person {name:'K'}) CALL algo.steinerTree([a, b, c], 'KNOWS', 'weight') YIELD source, target, weight, totalWeight RETURN weight, totalWeight",
 'dijkstra_default': "MATCH (a:Person {name:'A'}), (b:Person {name:'K'}) CALL algo.dijkstra(a, b, 'KNOWS', 'weight') YIELD path, weight RETURN weight",
 'astar_default': "MATCH (a:Person {name:'A'}), (b:Person {name:'K'}) CALL algo.astar(a, b, 'KNOWS', 'weight') YIELD path, weight RETURN weight",
 'bellmanford': "MATCH (a:Person {name:'A'}), (b:Person {name:'K'}) CALL algo.bellmanford(a, b, 'KNOWS', 'weight') YIELD path, weight, negativeCycle RETURN weight, negativeCycle",
 'kShortestPaths': "MATCH (a:Person {name:'A'}), (b:Person {name:'K'}) CALL algo.kShortestPaths(a, b, 2, 'KNOWS', 'weight') YIELD path, weight, rank RETURN rank, weight",
 'apsp': "CALL algo.apsp('weight', 'KNOWS') YIELD source, target, distance RETURN count(*) AS pairs, sum(distance) AS total",
 'maxFlow': "MATCH (a:Person {name:'A'}), (b:Person {name:'K'}) CALL algo.maxFlow(a, b, 'KNOWS', 'weight') YIELD maxFlow RETURN maxFlow",
 'bfs_default': "MATCH (a:Person {name:'A'}) CALL algo.bfs(a, 'KNOWS') YIELD node, depth RETURN node, depth",
 'dijkstra_singleSource_both': "MATCH (a:Person {name:'A'}) CALL algo.dijkstra.singleSource(a, 'KNOWS', 'weight', 'BOTH') YIELD node, cost RETURN node, cost",
 'sql_shortestPath': "SELECT shortestPath((SELECT FROM Person WHERE name='A'), (SELECT FROM Person WHERE name='K')).size() AS hops",
 'maxKCut': "CALL algo.maxKCut(2, {restarts: 20, seed: 7}) YIELD node, community, cutWeight RETURN cutWeight",
 'slpa': "CALL algo.slpa({iterations: 30, seed: 3}) YIELD node, communities RETURN count(*) AS rows",
}

def spec():
    out = []
    for kind in ('fwd', 'rev', 'alt'):
        vs = [{'t': 'Person', 'p': {'name': NAMES[i], 'id': i, 'community': COMM[i]}} for i in range(13)]
        es = [{'t': 'KNOWS', 'a': a, 'b': b, 'p': {'weight': float(W[i])}} for i, (a, b) in enumerate(orient(kind))]
        qs = []
        for k, q in Q.items():
            qs.append({'id': k, 'q': q, 'lang': 'sql' if q.startswith('SELECT') else 'opencypher'})
        out.append({'name': 'orient_' + kind, 'vertexTypes': ['Person'], 'edgeTypes': ['KNOWS'], 'vertices': vs, 'edges': es, 'queries': qs})
    return out

def norm(r):
    if 'error' in r: return 'ERROR ' + r['error'][:120]
    rows = [json.dumps(x, sort_keys=True) for x in r['rows']]
    return sorted(rows)

def check(respath):
    res = {}
    for line in open(respath):
        if line.startswith('{'):
            d = json.loads(line); res[(d['scenario'], d['id'])] = d
    for k in Q:
        a, b, c = (norm(res[('orient_' + o, k)]) for o in ('fwd', 'rev', 'alt'))
        if a == b == c: print('same  ', k)
        else:
            print('DIFF  ', k)
            for o, x in (('fwd', a), ('rev', b), ('alt', c)):
                s = x if isinstance(x, str) else ' | '.join(x)
                print('        ', o, s[:400])

if __name__ == '__main__':
    if sys.argv[1] == 'build': json.dump(spec(), open(sys.argv[2], 'w')); print('built')
    else: check(sys.argv[2])
