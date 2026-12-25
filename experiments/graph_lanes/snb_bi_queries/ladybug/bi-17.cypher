// rewrite: LadybugDB has no second label on a node (`Message` is `Post:Comment`); `to_hours` for `duration`, `NOT EXISTS`, and `person2 <> person3` in words, which LadybugDB does not get from one `MATCH` using each relationship once
MATCH
  (tag:Tag {name: $tag}),
  (person1:Person)<-[:HAS_CREATOR]-(message1:Post:Comment)-[:REPLY_OF*0..]->(post1:Post)<-[:CONTAINER_OF]-(forum1:Forum),
  (message1)-[:HAS_TAG]->(tag),
  (forum1)-[:HAS_MEMBER]->(person2:Person)<-[:HAS_CREATOR]-(comment:Comment)-[:HAS_TAG]->(tag),
  (forum1)-[:HAS_MEMBER]->(person3:Person)<-[:HAS_CREATOR]-(message2:Post:Comment),
  (comment)-[:REPLY_OF]->(message2)-[:REPLY_OF*0..]->(post2:Post)<-[:CONTAINER_OF]-(forum2:Forum)
MATCH (message2)-[:HAS_TAG]->(tag)
WHERE forum1.id <> forum2.id AND person2.id <> person3.id
  AND message2.creationDate > message1.creationDate + to_hours($delta)
  AND NOT EXISTS { MATCH (forum2)-[:HAS_MEMBER]->(person1) }
RETURN person1.id AS personId, count(DISTINCT message2) AS messageCount
ORDER BY messageCount DESC, personId ASC
LIMIT 10
