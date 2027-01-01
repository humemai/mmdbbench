// rewrite: HumemDB has no GDS projection: in one transaction the official weights of these dates are written as BI15_WEIGHT relationships (a), searched by `apoc.algo.dijkstra` (b), and deleted (c); the time includes all three and one commit
MATCH (pA:Person)-[:KNOWS]-(pB:Person)
WHERE pA.id < pB.id
OPTIONAL MATCH (pA)<-[:HAS_CREATOR]-(m1:Message)-[:REPLY_OF]-(m2:Message)-[:HAS_CREATOR]->(pB)
OPTIONAL MATCH (m1)-[:REPLY_OF*0..]->(:Post)<-[:CONTAINER_OF]-(forum:Forum)
  WHERE forum.creationDate >= $startDate AND forum.creationDate <= $endDate
WITH pA, pB, sum(CASE WHEN forum IS NULL THEN 0.0 WHEN 'Post' IN labels(m1) OR 'Post' IN labels(m2) THEN 1.0 ELSE 0.5 END) AS w
CREATE (pA)-[:BI15_WEIGHT {weight: 1.0 / (w + 1)}]->(pB);
MATCH (person1:Person {id: $person1Id}), (person2:Person {id: $person2Id})
CALL apoc.algo.dijkstra(person1, person2, 'BI15_WEIGHT', 'weight') YIELD weight
RETURN weight AS totalCost;
MATCH (:Person)-[e:BI15_WEIGHT]->(:Person)
DELETE e
