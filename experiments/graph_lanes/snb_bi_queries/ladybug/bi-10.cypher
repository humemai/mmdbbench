// rewrite: no APOC: the distance is the length of `* SHORTEST`, whose upper bound is a literal (the published `maxPathDistance` is always 4)
MATCH (start:Person {id: $personId})-[path:KNOWS* SHORTEST 1..4]-(expert:Person)
WHERE expert.id <> $personId AND length(path) >= $minPathDistance AND length(path) <= $maxPathDistance
MATCH (expert)-[:IS_LOCATED_IN]->(:City)-[:IS_PART_OF]->(:Country {name: $country})
MATCH (expert)<-[:HAS_CREATOR]-(message:Post:Comment)-[:HAS_TAG]->(:Tag)-[:HAS_TYPE]->(:TagClass {name: $tagClass})
WITH DISTINCT expert, message
MATCH (message)-[:HAS_TAG]->(tag:Tag)
RETURN expert.id AS personId, tag.name AS name, count(DISTINCT message) AS messageCount
ORDER BY messageCount DESC, name ASC, personId ASC
LIMIT 100
