// rewrite: `gds.shortestPath.dijkstra.stream` over the projected graph is HumemDB's `apoc.algo.dijkstra` over the weight relationships built in the load
MATCH
  (person1:Person)-[:IS_LOCATED_IN]->(city1:City {id: $city1Id}),
  (person2:Person)-[:IS_LOCATED_IN]->(city2:City {id: $city2Id})
CALL apoc.algo.dijkstra(person1, person2, 'BI19_WEIGHT', 'weight') YIELD weight
WITH person1.id AS person1Id, person2.id AS person2Id, weight AS totalWeight
ORDER BY totalWeight ASC, person1Id ASC, person2Id ASC
WITH collect({person1Id: person1Id, person2Id: person2Id, totalWeight: totalWeight}) AS results
UNWIND results AS result
WITH result.person1Id AS person1Id, result.person2Id AS person2Id, result.totalWeight AS totalWeight, results[0].totalWeight AS best
WHERE totalWeight = best
RETURN person1Id, person2Id, totalWeight
ORDER BY person1Id, person2Id
