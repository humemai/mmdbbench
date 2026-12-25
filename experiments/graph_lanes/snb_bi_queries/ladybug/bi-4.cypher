// rewrite: no `CALL { ... UNION ALL ... }`: the members of the top forums are matched first, then their messages in those forums (none is zero); `list_sort` keeps LadybugDB from evaluating the `collect` a second time, which it refuses
MATCH (country:Country)<-[:IS_PART_OF]-(:City)<-[:IS_LOCATED_IN]-(person:Person)<-[:HAS_MEMBER]-(forum:Forum)
WHERE forum.creationDate > $date
WITH country, forum, count(person) AS numberOfMembers
WITH forum.id AS forumId, max(numberOfMembers) AS members
ORDER BY members DESC, forumId ASC
LIMIT 100
WITH collect(forumId) AS collected
WITH list_sort(collected) AS top
MATCH (person:Person)<-[:HAS_MEMBER]-(member:Forum)
WHERE member.id IN top
WITH DISTINCT person, top
OPTIONAL MATCH (person)<-[:HAS_CREATOR]-(message:Post:Comment)-[:REPLY_OF*0..]->(post:Post)<-[:CONTAINER_OF]-(container:Forum)
WHERE container.id IN top
RETURN
  person.id AS personId, person.firstName AS firstName, person.lastName AS lastName, person.creationDate AS creationDate,
  count(DISTINCT message) AS messageCount
ORDER BY messageCount DESC, personId ASC
LIMIT 100
