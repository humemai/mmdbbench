-- rewrite: HumemDB's Cypher has no unbounded variable length (`REPLY_OF*0..`), so the thread is a recursive query in SQL
WITH RECURSIVE thread(postId, messageId) AS (
    SELECT id, id FROM Post WHERE creationDate >= :startDate AND creationDate <= :endDate
    UNION ALL
    SELECT t.postId, r.src FROM thread t JOIN Comment_replyOf_Post r ON r.dst = t.messageId
    UNION ALL
    SELECT t.postId, r.src FROM thread t JOIN Comment_replyOf_Comment r ON r.dst = t.messageId
), message AS (
    SELECT t.postId, t.messageId FROM thread t JOIN Post m ON m.id = t.messageId
     WHERE m.creationDate >= :startDate AND m.creationDate <= :endDate
    UNION ALL
    SELECT t.postId, t.messageId FROM thread t JOIN Comment m ON m.id = t.messageId
     WHERE m.creationDate >= :startDate AND m.creationDate <= :endDate
)
SELECT p.id, p.firstName, p.lastName, count(DISTINCT m.postId) AS threadCount, count(DISTINCT m.messageId) AS messageCount
  FROM message m
  JOIN Post_hasCreator_Person c ON c.src = m.postId
  JOIN Person p ON p.id = c.dst
 GROUP BY p.id, p.firstName, p.lastName
 ORDER BY messageCount DESC, p.id
 LIMIT 100
