// rewrite: LadybugDB has no GDS projection: the official weights are stored as relationships of their own, built in the load
MATCH
  (personA:Person)-[:KNOWS]-(personB:Person),
  (personA)-[saA:STUDY_AT]->(u:University)<-[saB:STUDY_AT]-(personB)
WHERE personA.id < personB.id
WITH personA, personB, min(abs(saA.classYear - saB.classYear)) + 1 AS weight
CREATE (personA)-[:BI20_WEIGHT {weight: weight}]->(personB)
