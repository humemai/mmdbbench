// rewrite: ArcadeDB has no GDS projection: the official weights are stored as edges of their own, built in the load
MATCH
  (personA:Person)-[:KNOWS]-(personB:Person),
  (personA)<-[:HAS_CREATOR]-(:Message)-[replyOf:REPLY_OF]-(:Message)-[:HAS_CREATOR]->(personB)
WHERE personA.id < personB.id
WITH personA, personB, count(replyOf) AS numInteractions
CREATE (personA)-[:BI19_WEIGHT {weight: CASE WHEN round(40-sqrt(numInteractions)) > 1 THEN round(40-sqrt(numInteractions)) ELSE 1 END}]->(personB)
