-- rewrite: HumemDB's Cypher has no unbounded variable length (`REPLY_OF*0..`), so the thread is a recursive query in SQL; the list parameter is a JSON array
WITH RECURSIVE thread(messageId) AS (
    SELECT id FROM Post WHERE language IN (SELECT value FROM json_each(:languages))
    UNION ALL
    SELECT r.src FROM thread t JOIN Comment_replyOf_Post r ON r.dst = t.messageId
    UNION ALL
    SELECT r.src FROM thread t JOIN Comment_replyOf_Comment r ON r.dst = t.messageId
), authored AS (
    SELECT c.dst AS personId
      FROM thread t JOIN Post m ON m.id = t.messageId JOIN Post_hasCreator_Person c ON c.src = m.id
     WHERE m.content IS NOT NULL AND m.length < :lengthThreshold AND m.creationDate > :startDate
    UNION ALL
    SELECT c.dst
      FROM thread t JOIN Comment m ON m.id = t.messageId JOIN Comment_hasCreator_Person c ON c.src = m.id
     WHERE m.content IS NOT NULL AND m.length < :lengthThreshold AND m.creationDate > :startDate
), counts AS (
    SELECT personId, count(*) AS n FROM authored GROUP BY personId
)
SELECT coalesce(c.n, 0) AS messageCount, count(*) AS personCount
  FROM Person p LEFT JOIN counts c ON c.personId = p.id
 GROUP BY messageCount
 ORDER BY personCount DESC, messageCount DESC
