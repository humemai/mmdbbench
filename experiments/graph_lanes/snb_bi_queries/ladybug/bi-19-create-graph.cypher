// rewrite: LadybugDB has no GDS projection: the official weights are stored as relationships of their own, built in the load
MATCH
  (personA:Person)-[:KNOWS]-(personB:Person),
  (personA)<-[:HAS_CREATOR]-(:Post:Comment)-[replyOf:REPLY_OF]-(:Post:Comment)-[:HAS_CREATOR]->(personB)
WHERE personA.id < personB.id
WITH personA, personB, count(replyOf) AS numInteractions
CREATE (personA)-[:BI19_WEIGHT {weight: CASE WHEN round(40 - sqrt(numInteractions), 0) > 1 THEN CAST(round(40 - sqrt(numInteractions), 0) AS INT64) ELSE 1 END}]->(personB)
