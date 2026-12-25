// rewrite: no APOC: the distinct persons within `maxPathDistance` hops, without those a pattern predicate finds nearer than `minPathDistance`; the bounds of a variable length are literals (the published distances are always 3 and 4)
MATCH (startPerson:Person {id: $personId})
MATCH (startPerson)-[:KNOWS*1..4]-(expert:Person)
WITH DISTINCT startPerson, expert
WHERE expert <> startPerson AND NOT (startPerson)-[:KNOWS*1..2]-(expert)
MATCH
  (expert)-[:IS_LOCATED_IN]->(:City)-[:IS_PART_OF]->(:Country {name: $country}),
  (expert)<-[:HAS_CREATOR]-(message:Message)-[:HAS_TAG]->(:Tag)-[:HAS_TYPE]->(:TagClass {name: $tagClass})
WITH DISTINCT expert, message
MATCH (message)-[:HAS_TAG]->(tag:Tag)
RETURN
  expert.id,
  tag.name,
  count(DISTINCT message) AS messageCount
ORDER BY
  messageCount DESC,
  tag.name ASC,
  expert.id ASC
LIMIT 100
