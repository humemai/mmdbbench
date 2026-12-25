// rewrite: the GDS Dijkstra is LadybugDB's `* WSHORTEST` over the weight relationships built in the load
MATCH (person1:Person)-[:IS_LOCATED_IN]->(city1:City {id: $city1Id}), (person2:Person)-[:IS_LOCATED_IN]->(city2:City {id: $city2Id})
MATCH (person1)-[path:BI19_WEIGHT* WSHORTEST(weight)]-(person2)
WITH min(CAST(cost(path) AS INT64)) AS best, collect([CAST(cost(path) AS INT64), person1.id, person2.id]) AS found
UNWIND found AS result
WITH best, result
WHERE result[1] = best
RETURN result[2] AS person1Id, result[3] AS person2Id, result[1] AS totalWeight
ORDER BY person1Id, person2Id
