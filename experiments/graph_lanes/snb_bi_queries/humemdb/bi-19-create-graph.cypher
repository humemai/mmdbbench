// rewrite: HumemDB has no GDS projection: the official weights are stored as relationships of their own, built in the load; HumemDB 0.11.0 has no `sqrt`, so round(sqrt(n)) is the count of integers r >= 0 with r*r + r < n, and the weight max(40 - that, 1) is the official one
MATCH
  (personA:Person)-[:KNOWS]-(personB:Person),
  (personA)<-[:HAS_CREATOR]-(:Message)-[replyOf:REPLY_OF]-(:Message)-[:HAS_CREATOR]->(personB)
WHERE personA.id < personB.id
WITH personA, personB, count(replyOf) AS numInteractions
CREATE (personA)-[:BI19_WEIGHT {weight: toFloat(40 - size([r IN [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38] WHERE r * r + r < numInteractions]))}]->(personB)
