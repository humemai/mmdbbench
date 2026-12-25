-- rewrite: the official Umbra SQL ported to SQLite: the reply and like counts are correlated subqueries (SQLite would count them for every message)
WITH detail AS (
    SELECT m.CreatorPersonId AS CreatorPersonId
         , sum((SELECT count(*) FROM Message c WHERE c.ParentMessageId = m.MessageId)) AS replyCount
         , sum((SELECT count(*) FROM Person_likes_Message l WHERE l.MessageId = m.MessageId)) AS likeCount
         , count(*) AS messageCount
      FROM Tag
      JOIN Message_hasTag_Tag mt ON mt.TagId = Tag.id
      JOIN Message m ON m.MessageId = mt.MessageId
     WHERE Tag.name = :tag
     GROUP BY m.CreatorPersonId
)
SELECT CreatorPersonId, replyCount, likeCount, messageCount, 1*messageCount + 2*replyCount + 10*likeCount AS score
  FROM detail
 ORDER BY score DESC, CreatorPersonId
 LIMIT 100
