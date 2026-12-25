-- rewrite: the official Umbra SQL ported to SQLite: year and month from the epoch milliseconds
WITH Zombies AS MATERIALIZED (
    SELECT Person.id AS zombieid
      FROM Country
      JOIN City ON City.PartOfCountryId = Country.id
      JOIN Person ON Person.LocationCityId = City.id
      LEFT JOIN Message m ON Person.id = m.CreatorPersonId AND m.creationDate < :endDate
     WHERE Country.name = :country AND Person.creationDate < :endDate
     GROUP BY Person.id, Person.creationDate
    HAVING count(m.MessageId) < 12 * CAST(strftime('%Y', :endDate / 1000, 'unixepoch') AS INTEGER) + CAST(strftime('%m', :endDate / 1000, 'unixepoch') AS INTEGER)
                             - (12 * CAST(strftime('%Y', Person.creationDate / 1000, 'unixepoch') AS INTEGER) + CAST(strftime('%m', Person.creationDate / 1000, 'unixepoch') AS INTEGER))
                             + 1
), likes AS (
    SELECT z.zombieid, count(*) AS totalLikeCount, sum(p.id IN (SELECT zombieid FROM Zombies)) AS zombieLikeCount
      FROM Zombies z
      JOIN Message m ON m.CreatorPersonId = z.zombieid
      JOIN Person_likes_Message l ON l.MessageId = m.MessageId
      JOIN Person p ON p.id = l.PersonId
     WHERE p.creationDate < :endDate
     GROUP BY z.zombieid
)
SELECT z.zombieid, coalesce(l.zombieLikeCount, 0), coalesce(l.totalLikeCount, 0)
     , CASE WHEN l.totalLikeCount > 0 THEN l.zombieLikeCount * 1.0 / l.totalLikeCount ELSE 0.0 END AS zombieScore
  FROM Zombies z LEFT JOIN likes l ON z.zombieid = l.zombieid
 ORDER BY zombieScore DESC, z.zombieid
 LIMIT 100
