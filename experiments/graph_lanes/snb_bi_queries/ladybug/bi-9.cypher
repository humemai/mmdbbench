// rewrite: LadybugDB has no second label on a node (`Message` is `Post:Comment`)
MATCH (person:Person)<-[:HAS_CREATOR]-(post:Post)<-[:REPLY_OF*0..]-(reply:Post:Comment)
WHERE post.creationDate >= $startDate AND post.creationDate <= $endDate
  AND reply.creationDate >= $startDate AND reply.creationDate <= $endDate
RETURN
  person.id AS personId, person.firstName AS firstName, person.lastName AS lastName,
  count(DISTINCT post) AS threadCount, count(DISTINCT reply) AS messageCount
ORDER BY messageCount DESC, personId ASC
LIMIT 100
