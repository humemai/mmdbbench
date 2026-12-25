-- rewrite: the official Umbra SQL ported to SQLite: `DISTINCT ON (cityId)` is `row_number()`, and the two directions of a pair are scored in one row
WITH pairs AS MATERIALIZED (
    SELECT p1.id AS a, p2.id AS b, City1.id AS cityId, City1.name AS cityName
      FROM Country c1
      JOIN City City1 ON City1.PartOfCountryId = c1.id
      JOIN Person p1 ON p1.LocationCityId = City1.id
      JOIN Person_knows_Person k ON k.Person1Id = p1.id
      JOIN Person p2 ON p2.id = k.Person2Id
      JOIN City City2 ON City2.id = p2.LocationCityId
      JOIN Country c2 ON c2.id = City2.PartOfCountryId
     WHERE c1.name = :country1 AND c2.name = :country2
), scored AS (
    SELECT a, b, cityId, cityName
         , 4 * EXISTS (SELECT 1 FROM Message r JOIN Message m ON m.MessageId = r.ParentMessageId WHERE r.CreatorPersonId = a AND m.CreatorPersonId = b)
         + 1 * EXISTS (SELECT 1 FROM Message r JOIN Message m ON m.MessageId = r.ParentMessageId WHERE r.CreatorPersonId = b AND m.CreatorPersonId = a)
         + 10 * EXISTS (SELECT 1 FROM Person_likes_Message l JOIN Message m ON m.MessageId = l.MessageId WHERE l.PersonId = a AND m.CreatorPersonId = b)
         + 1 * EXISTS (SELECT 1 FROM Person_likes_Message l JOIN Message m ON m.MessageId = l.MessageId WHERE l.PersonId = b AND m.CreatorPersonId = a) AS score
      FROM pairs
), ranked AS (
    SELECT *, row_number() OVER (PARTITION BY cityId ORDER BY score DESC, a, b) AS rn FROM scored
)
SELECT a, b, cityName, score FROM ranked WHERE rn = 1 ORDER BY score DESC, a, b LIMIT 100
