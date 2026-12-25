-- rewrite: the official Umbra SQL ported to SQLite: `creationDate::date = :date` is a range of one day in milliseconds
WITH subgraphA AS MATERIALIZED (
    SELECT DISTINCT m.CreatorPersonId AS PersonId, m.MessageId
      FROM Tag
      JOIN Message_hasTag_Tag mt ON mt.TagId = Tag.id
      JOIN Message m ON m.MessageId = mt.MessageId AND m.creationDate >= :dateA AND m.creationDate < :dateA + 86400000
     WHERE Tag.name = :tagA
), subgraphB AS MATERIALIZED (
    SELECT DISTINCT m.CreatorPersonId AS PersonId, m.MessageId
      FROM Tag
      JOIN Message_hasTag_Tag mt ON mt.TagId = Tag.id
      JOIN Message m ON m.MessageId = mt.MessageId AND m.creationDate >= :dateB AND m.creationDate < :dateB + 86400000
     WHERE Tag.name = :tagB
), personA AS (
    SELECT s.PersonId, count(DISTINCT s.MessageId) AS cm
      FROM subgraphA s LEFT JOIN Person_knows_Person k ON k.Person1Id = s.PersonId AND k.Person2Id IN (SELECT PersonId FROM subgraphA)
     GROUP BY s.PersonId
    HAVING count(DISTINCT k.Person2Id) <= :maxKnowsLimit
), personB AS (
    SELECT s.PersonId, count(DISTINCT s.MessageId) AS cm
      FROM subgraphB s LEFT JOIN Person_knows_Person k ON k.Person1Id = s.PersonId AND k.Person2Id IN (SELECT PersonId FROM subgraphB)
     GROUP BY s.PersonId
    HAVING count(DISTINCT k.Person2Id) <= :maxKnowsLimit
)
SELECT a.PersonId, a.cm, b.cm FROM personA a JOIN personB b ON b.PersonId = a.PersonId ORDER BY a.cm + b.cm DESC, a.PersonId LIMIT 20
