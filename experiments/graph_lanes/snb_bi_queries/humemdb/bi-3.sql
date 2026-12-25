-- rewrite: HumemDB's Cypher has no unbounded variable length (`REPLY_OF*0..`), so the thread is a recursive query in SQL
WITH RECURSIVE forums AS (
    SELECT f.id, f.title, f.creationDate, m.dst AS moderator
      FROM Country c
      JOIN City_isPartOf_Country cc ON cc.dst = c.id
      JOIN Person_isLocatedIn_City pc ON pc.dst = cc.src
      JOIN Forum_hasModerator_Person m ON m.dst = pc.src
      JOIN Forum f ON f.id = m.src
     WHERE c.name = :country
), thread(forumId, messageId) AS (
    SELECT f.id, co.dst FROM forums f JOIN Forum_containerOf_Post co ON co.src = f.id
    UNION ALL
    SELECT t.forumId, r.src FROM thread t JOIN Comment_replyOf_Post r ON r.dst = t.messageId
    UNION ALL
    SELECT t.forumId, r.src FROM thread t JOIN Comment_replyOf_Comment r ON r.dst = t.messageId
), tags AS (
    SELECT h.src AS tagId FROM TagClass c JOIN Tag_hasType_TagClass h ON h.dst = c.id WHERE c.name = :tagClass
), tagged AS (
    SELECT src AS messageId FROM Post_hasTag_Tag WHERE dst IN (SELECT tagId FROM tags)
    UNION
    SELECT src FROM Comment_hasTag_Tag WHERE dst IN (SELECT tagId FROM tags)
)
SELECT f.id, f.title, f.creationDate, f.moderator, count(DISTINCT t.messageId) AS messageCount
  FROM forums f
  JOIN thread t ON t.forumId = f.id
 WHERE t.messageId IN (SELECT messageId FROM tagged)
 GROUP BY f.id, f.title, f.creationDate, f.moderator
 ORDER BY messageCount DESC, f.id
 LIMIT 20
