-- rewrite: the official Umbra SQL ported to SQLite (the same text)
WITH Person_interested_in_Tag AS (
    SELECT pt.PersonId FROM Tag JOIN Person_hasInterest_Tag pt ON pt.TagId = Tag.id WHERE Tag.name = :tag
), Person_Message_score AS (
    SELECT m.CreatorPersonId AS PersonId, count(*) AS message_score
      FROM Tag
      JOIN Message_hasTag_Tag mt ON mt.TagId = Tag.id
      JOIN Message m ON mt.MessageId = m.MessageId AND :startDate < m.creationDate
     WHERE Tag.name = :tag AND m.creationDate < :endDate
     GROUP BY m.CreatorPersonId
), Person_score AS MATERIALIZED (
    SELECT coalesce(i.PersonId, s.PersonId) AS PersonId
         , CASE WHEN i.PersonId IS NULL THEN 0 ELSE 100 END + coalesce(s.message_score, 0) AS score
      FROM Person_interested_in_Tag i FULL JOIN Person_Message_score s ON i.PersonId = s.PersonId
)
SELECT p.PersonId, p.score AS score, coalesce(sum(f.score), 0) AS friendsScore
  FROM Person_score p
  LEFT JOIN Person_knows_Person k ON k.Person1Id = p.PersonId
  LEFT JOIN Person_score f ON f.PersonId = k.Person2Id
 GROUP BY p.PersonId, p.score
 ORDER BY p.score + coalesce(sum(f.score), 0) DESC, p.PersonId
 LIMIT 100
