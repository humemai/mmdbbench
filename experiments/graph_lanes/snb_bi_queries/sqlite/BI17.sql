-- rewrite: the official Umbra SQL ported to SQLite: `':delta hour'::interval` is :delta * 3600000 milliseconds
WITH MyMessage AS MATERIALIZED (
    SELECT m.* FROM Tag JOIN Message_hasTag_Tag mt ON mt.TagId = Tag.id JOIN Message m ON m.MessageId = mt.MessageId WHERE Tag.name = :tag
)
SELECT m1.CreatorPersonId, count(DISTINCT m2.MessageId) AS messageCount
  FROM MyMessage m1
  JOIN MyMessage m2 ON m1.creationDate + :delta * 3600000 < m2.creationDate
  JOIN MyMessage c ON c.ParentMessageId = m2.MessageId
  JOIN Forum_hasMember_Person h2 ON h2.ForumId = m1.ContainerForumId AND h2.PersonId = c.CreatorPersonId
  JOIN Forum_hasMember_Person h3 ON h3.ForumId = m1.ContainerForumId AND h3.PersonId = m2.CreatorPersonId
 WHERE m1.ContainerForumId <> m2.ContainerForumId
   AND h2.PersonId <> h3.PersonId
   AND NOT EXISTS (SELECT 1 FROM Forum_hasMember_Person h1 WHERE h1.ForumId = m2.ContainerForumId AND h1.PersonId = m1.CreatorPersonId)
 GROUP BY m1.CreatorPersonId
 ORDER BY messageCount DESC, m1.CreatorPersonId
 LIMIT 10
