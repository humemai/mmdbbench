-- rewrite: the official Umbra SQL ported to SQLite (the same text)
WITH MyMessage AS MATERIALIZED (
    SELECT mt.MessageId FROM Tag JOIN Message_hasTag_Tag mt ON mt.TagId = Tag.id WHERE Tag.name = :tag
)
SELECT RelatedTag.name, count(*) AS count
  FROM MyMessage p
  CROSS JOIN Message c ON p.MessageId = c.ParentMessageId
  JOIN Message_hasTag_Tag ct ON c.MessageId = ct.MessageId
  JOIN Tag RelatedTag ON RelatedTag.id = ct.TagId
 WHERE c.MessageId NOT IN (SELECT MessageId FROM MyMessage)
 GROUP BY RelatedTag.name
 ORDER BY count DESC, RelatedTag.name
 LIMIT 100
