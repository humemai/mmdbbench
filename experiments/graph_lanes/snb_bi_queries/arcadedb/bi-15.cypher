// rewrite: ArcadeDB has no GDS projection: the weights of these dates are written as BI15_WEIGHT edges, read by `algo.dijkstra`, and deleted in the same statement; a friendship without interaction has no such edge and its KNOWS edge weighs 1; the time includes writing and deleting the weights and one commit
CALL {
  MATCH (forum:Forum)
  WHERE forum.creationDate >= $startDate AND forum.creationDate <= $endDate
  MATCH (forum)-[:CONTAINER_OF]->(:Post)<-[:REPLY_OF*0..]-(m1:Message)<-[:REPLY_OF]-(m2:Message)
  MATCH (m1)-[:HAS_CREATOR]->(pA:Person), (m2)-[:HAS_CREATOR]->(pB:Person)
  WHERE (pA)-[:KNOWS]-(pB)
  WITH
    CASE WHEN pA.id < pB.id THEN pA ELSE pB END AS a,
    CASE WHEN pA.id < pB.id THEN pB ELSE pA END AS b,
    sum(CASE WHEN m1:Post THEN 1.0 ELSE 0.5 END) AS w
  CREATE (a)-[e:BI15_WEIGHT {weight: 1.0 / (w + 1)}]->(b)
  RETURN collect(e) AS weights
}
CALL {
  MATCH (person1:Person {id: $person1Id}), (person2:Person {id: $person2Id})
  CALL algo.dijkstra(person1, person2, 'KNOWS|BI15_WEIGHT', 'weight', 'BOTH') YIELD weight
  RETURN weight AS cost
  UNION ALL
  RETURN -1.0 AS cost
}
WITH weights, max(cost) AS totalCost
FOREACH (e IN weights | DELETE e)
RETURN totalCost
