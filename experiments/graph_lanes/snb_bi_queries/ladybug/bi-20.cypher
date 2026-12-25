// rewrite: the GDS Dijkstra is LadybugDB's `* WSHORTEST` over the weight relationships built in the load
MATCH (company:Company {name: $company})<-[:WORK_AT]-(person1:Person), (person2:Person {id: $person2Id})
WHERE person1.id <> $person2Id
MATCH (person1)-[path:BI20_WEIGHT* WSHORTEST(weight)]-(person2)
WITH min(CAST(cost(path) AS INT64)) AS best, collect([CAST(cost(path) AS INT64), person1.id]) AS found
UNWIND found AS result
WITH best, result
WHERE result[1] = best
RETURN result[2] AS person1Id, result[1] AS totalWeight
ORDER BY person1Id ASC
LIMIT 20
