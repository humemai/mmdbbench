-- rewrite: HumemDB's Cypher has no `duration()` arithmetic, so in SQL: `strftime` adds the 100 and 200 days and writes them in the stored form of the instants
WITH window AS (
    SELECT strftime('%Y-%m-%dT%H:%M:%S+00:00', :date, '+100 days') AS middle
         , strftime('%Y-%m-%dT%H:%M:%S+00:00', :date, '+200 days') AS stop
), tags AS (
    SELECT t.id, t.name FROM TagClass c JOIN Tag_hasType_TagClass h ON h.dst = c.id JOIN Tag t ON t.id = h.src WHERE c.name = :tagClass
), tagged AS (
    SELECT t.id AS tagId, m.creationDate FROM tags t JOIN Post_hasTag_Tag h ON h.dst = t.id JOIN Post m ON m.id = h.src
    UNION ALL
    SELECT t.id, m.creationDate FROM tags t JOIN Comment_hasTag_Tag h ON h.dst = t.id JOIN Comment m ON m.id = h.src
), counts AS (
    SELECT tagId
         , count(CASE WHEN creationDate < middle THEN 1 END) AS countWindow1
         , count(CASE WHEN creationDate >= middle THEN 1 END) AS countWindow2
      FROM tagged, window
     WHERE creationDate >= :date AND creationDate < stop
     GROUP BY tagId
)
SELECT t.name, coalesce(countWindow1, 0), coalesce(countWindow2, 0), abs(coalesce(countWindow1, 0) - coalesce(countWindow2, 0)) AS diff
  FROM tags t LEFT JOIN counts c ON c.tagId = t.id
 ORDER BY diff DESC, t.name
 LIMIT 100
