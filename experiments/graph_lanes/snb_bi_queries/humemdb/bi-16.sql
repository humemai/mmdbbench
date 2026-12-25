-- rewrite: HumemDB's Cypher has no `date()` of an instant and no `CALL { }` subquery, so in SQL: the day is the first ten characters of the stored ISO-8601 instant
WITH tagged(letter, personId, messageId) AS MATERIALIZED (
    SELECT 'A', c.dst, m.id FROM Tag t JOIN Post_hasTag_Tag h ON h.dst = t.id JOIN Post m ON m.id = h.src JOIN Post_hasCreator_Person c ON c.src = m.id
     WHERE t.name = :tagA AND substr(m.creationDate, 1, 10) = substr(:dateA, 1, 10)
    UNION ALL
    SELECT 'A', c.dst, m.id FROM Tag t JOIN Comment_hasTag_Tag h ON h.dst = t.id JOIN Comment m ON m.id = h.src JOIN Comment_hasCreator_Person c ON c.src = m.id
     WHERE t.name = :tagA AND substr(m.creationDate, 1, 10) = substr(:dateA, 1, 10)
    UNION ALL
    SELECT 'B', c.dst, m.id FROM Tag t JOIN Post_hasTag_Tag h ON h.dst = t.id JOIN Post m ON m.id = h.src JOIN Post_hasCreator_Person c ON c.src = m.id
     WHERE t.name = :tagB AND substr(m.creationDate, 1, 10) = substr(:dateB, 1, 10)
    UNION ALL
    SELECT 'B', c.dst, m.id FROM Tag t JOIN Comment_hasTag_Tag h ON h.dst = t.id JOIN Comment m ON m.id = h.src JOIN Comment_hasCreator_Person c ON c.src = m.id
     WHERE t.name = :tagB AND substr(m.creationDate, 1, 10) = substr(:dateB, 1, 10)
), friends(person, friend) AS (
    SELECT src, dst FROM Person_knows_Person
    UNION ALL
    SELECT dst, src FROM Person_knows_Person
), authors AS MATERIALIZED (
    SELECT DISTINCT letter, personId FROM tagged
), results AS (
    SELECT s.letter, s.personId, count(DISTINCT s.messageId) AS cm
      FROM tagged s
      LEFT JOIN friends f ON f.person = s.personId AND EXISTS (SELECT 1 FROM authors a WHERE a.letter = s.letter AND a.personId = f.friend)
     GROUP BY s.letter, s.personId
    HAVING count(DISTINCT f.friend) <= :maxKnowsLimit
)
SELECT a.personId, a.cm, b.cm
  FROM results a JOIN results b ON b.personId = a.personId AND b.letter = 'B'
 WHERE a.letter = 'A'
 ORDER BY a.cm + b.cm DESC, a.personId
 LIMIT 20
