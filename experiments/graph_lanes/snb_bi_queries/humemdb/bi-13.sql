-- rewrite: a collected list of nodes cannot be unwound and also read later (`likerZombie IN zombies`, `read.with`), so in SQL: the year and month are characters of the stored ISO-8601 instant
WITH message AS (
    SELECT c.src AS messageId, c.dst AS creator, m.creationDate FROM Post_hasCreator_Person c JOIN Post m ON m.id = c.src
    UNION ALL
    SELECT c.src, c.dst, m.creationDate FROM Comment_hasCreator_Person c JOIN Comment m ON m.id = c.src
), zombies AS MATERIALIZED (
    SELECT p.id
      FROM Country co
      JOIN City_isPartOf_Country cc ON cc.dst = co.id
      JOIN Person_isLocatedIn_City pc ON pc.dst = cc.src
      JOIN Person p ON p.id = pc.src
      LEFT JOIN message m ON m.creator = p.id AND m.creationDate < :endDate
     WHERE co.name = :country AND p.creationDate < :endDate
     GROUP BY p.id, p.creationDate
    HAVING count(m.messageId) < 12 * (substr(:endDate, 1, 4) - substr(p.creationDate, 1, 4)) + (substr(:endDate, 6, 2) - substr(p.creationDate, 6, 2)) + 1
), liked AS (
    SELECT z.id AS zombie, l.src AS liker FROM zombies z JOIN Post_hasCreator_Person c ON c.dst = z.id JOIN Person_likes_Post l ON l.dst = c.src
    UNION ALL
    SELECT z.id, l.src FROM zombies z JOIN Comment_hasCreator_Person c ON c.dst = z.id JOIN Person_likes_Comment l ON l.dst = c.src
), counts AS (
    SELECT l.zombie, count(*) AS total, sum(l.liker IN (SELECT id FROM zombies)) AS fromZombies
      FROM liked l JOIN Person p ON p.id = l.liker
     WHERE p.creationDate < :endDate
     GROUP BY l.zombie
)
SELECT z.id, coalesce(c.fromZombies, 0), coalesce(c.total, 0)
     , CASE WHEN c.total > 0 THEN c.fromZombies * 1.0 / c.total ELSE 0.0 END AS zombieScore
  FROM zombies z LEFT JOIN counts c ON c.zombie = z.id
 ORDER BY zombieScore DESC, z.id
 LIMIT 100
