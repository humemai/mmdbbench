// rewrite: no `CALL { ... }` per parameter row: the two tags are two matches in a row, and `date()` equality is a range of one day
MATCH (person1:Person)<-[:HAS_CREATOR]-(message1:Post:Comment)-[:HAS_TAG]->(tag:Tag {name: $tagA})
WHERE message1.creationDate >= $dateA AND message1.creationDate < $dateA + interval('1 day')
OPTIONAL MATCH (person1)-[:KNOWS]-(person2:Person)<-[:HAS_CREATOR]-(message2:Post:Comment)-[:HAS_TAG]->(tag)
WHERE message2.creationDate >= $dateA AND message2.creationDate < $dateA + interval('1 day')
WITH person1, count(DISTINCT message1) AS messageCountA, count(DISTINCT person2) AS friends
WHERE friends <= $maxKnowsLimit
MATCH (person1)<-[:HAS_CREATOR]-(message1:Post:Comment)-[:HAS_TAG]->(tag:Tag {name: $tagB})
WHERE message1.creationDate >= $dateB AND message1.creationDate < $dateB + interval('1 day')
OPTIONAL MATCH (person1)-[:KNOWS]-(person2:Person)<-[:HAS_CREATOR]-(message2:Post:Comment)-[:HAS_TAG]->(tag)
WHERE message2.creationDate >= $dateB AND message2.creationDate < $dateB + interval('1 day')
WITH person1, messageCountA, count(DISTINCT message1) AS messageCountB, count(DISTINCT person2) AS friends
WHERE friends <= $maxKnowsLimit
RETURN person1.id AS personId, messageCountA, messageCountB
ORDER BY messageCountA + messageCountB DESC, personId ASC
LIMIT 20
