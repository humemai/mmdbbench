// rewrite: LadybugDB has no second label on a node (`Message` is `Post:Comment`), and a like is named by its two ends
MATCH (tag:Tag {name: $tag})<-[:HAS_TAG]-(message1:Post:Comment)-[:HAS_CREATOR]->(person1:Person)
OPTIONAL MATCH (message1)<-[:LIKES]-(person2:Person)
WITH DISTINCT person1, person2
OPTIONAL MATCH (person2)<-[:HAS_CREATOR]-(message2:Post:Comment)<-[:LIKES]-(person3:Person)
WITH DISTINCT person1, person2, message2.id AS messageId, person3.id AS likerId
RETURN person1.id AS personId, count(likerId) AS authorityScore
ORDER BY authorityScore DESC, personId ASC
LIMIT 100
