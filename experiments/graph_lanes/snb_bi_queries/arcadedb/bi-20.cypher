// rewrite: `gds.shortestPath.dijkstra.stream` over the projected graph is ArcadeDB's `algo.dijkstra` over the weight edges built in the load
MATCH
  (company:Company {name: $company})<-[:WORK_AT]-(person1:Person),
  (person2:Person {id: $person2Id})
WHERE person1.id <> $person2Id
CALL algo.dijkstra(person1, person2, 'BI20_WEIGHT', 'weight', 'BOTH') YIELD weight
WITH person1.id AS person1Id, weight AS totalWeight
ORDER BY totalWeight ASC
WITH collect({person1Id: person1Id, totalWeight: totalWeight}) AS results
UNWIND results AS result
WITH result.person1Id AS person1Id, result.totalWeight AS totalWeight, results[0].totalWeight AS best
WHERE totalWeight = best
RETURN person1Id, totalWeight
ORDER BY person1Id ASC
LIMIT 20
