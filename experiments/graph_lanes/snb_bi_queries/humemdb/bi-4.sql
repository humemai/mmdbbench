-- rewrite: HumemDB's Cypher has no `CALL { }` subquery, `UNION ALL` (0.5.1, 0.6.0), or unbounded `REPLY_OF*0..`, so in SQL with a recursive thread
WITH RECURSIVE perCountry AS (
    SELECT fm.src AS forumId, cc.dst AS countryId, count(*) AS members
      FROM Forum_hasMember_Person fm
      JOIN Person_isLocatedIn_City pc ON pc.src = fm.dst
      JOIN City_isPartOf_Country cc ON cc.src = pc.dst
     GROUP BY fm.src, cc.dst
), top AS MATERIALIZED (
    SELECT f.id, max(p.members) AS members
      FROM perCountry p JOIN Forum f ON f.id = p.forumId
     WHERE f.creationDate > :date
     GROUP BY f.id
     ORDER BY members DESC, f.id
     LIMIT 100
), thread(messageId) AS (
    SELECT co.dst FROM top JOIN Forum_containerOf_Post co ON co.src = top.id
    UNION ALL
    SELECT r.src FROM thread t JOIN Comment_replyOf_Post r ON r.dst = t.messageId
    UNION ALL
    SELECT r.src FROM thread t JOIN Comment_replyOf_Comment r ON r.dst = t.messageId
), authored AS (
    SELECT c.dst AS personId FROM thread t JOIN Post_hasCreator_Person c ON c.src = t.messageId
    UNION ALL
    SELECT c.dst FROM thread t JOIN Comment_hasCreator_Person c ON c.src = t.messageId
), counts AS (
    SELECT personId, count(*) AS messageCount FROM authored GROUP BY personId
), members AS (
    SELECT DISTINCT fm.dst AS id FROM top JOIN Forum_hasMember_Person fm ON fm.src = top.id
)
SELECT p.id, p.firstName, p.lastName, p.creationDate, coalesce(c.messageCount, 0) AS messageCount
  FROM members m
  JOIN Person p ON p.id = m.id
  LEFT JOIN counts c ON c.personId = p.id
 ORDER BY messageCount DESC, p.id
 LIMIT 100
