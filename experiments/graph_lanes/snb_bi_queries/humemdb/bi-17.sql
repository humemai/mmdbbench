-- rewrite: HumemDB's Cypher has no unbounded variable length (`REPLY_OF*0..`) and no `duration()` arithmetic, so in SQL: a recursive thread, and instants in milliseconds
WITH RECURSIVE thread(forumId, messageId) AS MATERIALIZED (
    SELECT src, dst FROM Forum_containerOf_Post
    UNION ALL
    SELECT t.forumId, r.src FROM thread t JOIN Comment_replyOf_Post r ON r.dst = t.messageId
    UNION ALL
    SELECT t.forumId, r.src FROM thread t JOIN Comment_replyOf_Comment r ON r.dst = t.messageId
), tagged AS (
    SELECT h.src AS messageId, m.creationDate, c.dst AS creator
      FROM Tag g JOIN Post_hasTag_Tag h ON h.dst = g.id JOIN Post m ON m.id = h.src JOIN Post_hasCreator_Person c ON c.src = m.id
     WHERE g.name = :tag
    UNION ALL
    SELECT h.src, m.creationDate, c.dst
      FROM Tag g JOIN Comment_hasTag_Tag h ON h.dst = g.id JOIN Comment m ON m.id = h.src JOIN Comment_hasCreator_Person c ON c.src = m.id
     WHERE g.name = :tag
), message AS MATERIALIZED (
    SELECT x.messageId, x.creator, t.forumId
         , CAST(strftime('%s', x.creationDate) AS INTEGER) * 1000 + CAST(substr(strftime('%f', x.creationDate), 4, 3) AS INTEGER) AS ms
      FROM tagged x JOIN thread t ON t.messageId = x.messageId
), reply AS MATERIALIZED (
    SELECT c.messageId, c.creator, r.dst AS parent FROM message c JOIN Comment_replyOf_Post r ON r.src = c.messageId
    UNION ALL
    SELECT c.messageId, c.creator, r.dst FROM message c JOIN Comment_replyOf_Comment r ON r.src = c.messageId
)
SELECT m1.creator, count(DISTINCT m2.messageId) AS messageCount
  FROM message m1
  JOIN message m2 ON m2.ms > m1.ms + :delta * 3600000 AND m2.forumId <> m1.forumId
  JOIN reply c ON c.parent = m2.messageId
  JOIN Forum_hasMember_Person h2 ON h2.src = m1.forumId AND h2.dst = c.creator
  JOIN Forum_hasMember_Person h3 ON h3.src = m1.forumId AND h3.dst = m2.creator
 WHERE h2.dst <> h3.dst
   AND NOT EXISTS (SELECT 1 FROM Forum_hasMember_Person h1 WHERE h1.src = m2.forumId AND h1.dst = m1.creator)
 GROUP BY m1.creator
 ORDER BY messageCount DESC, m1.creator
 LIMIT 10
