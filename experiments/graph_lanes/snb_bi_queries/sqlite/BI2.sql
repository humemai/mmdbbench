-- rewrite: the official Umbra SQL ported to SQLite: `INTERVAL '100 days'` is 100 * 86400000 milliseconds
WITH MyTag AS (
    SELECT Tag.id AS id, Tag.name AS name FROM TagClass JOIN Tag ON Tag.TypeTagClassId = TagClass.id WHERE TagClass.name = :tagClass
), detail AS (
    SELECT t.id AS TagId
         , count(CASE WHEN m.creationDate <  :date + 8640000000 THEN m.MessageId END) AS countMonth1
         , count(CASE WHEN m.creationDate >= :date + 8640000000 THEN m.MessageId END) AS countMonth2
      FROM MyTag t
      CROSS JOIN Message_hasTag_Tag mt ON mt.TagId = t.id
      JOIN Message m ON m.MessageId = mt.MessageId AND m.creationDate >= :date AND m.creationDate < :date + 17280000000
     GROUP BY t.id
)
SELECT t.name, coalesce(countMonth1, 0), coalesce(countMonth2, 0), abs(coalesce(countMonth1, 0) - coalesce(countMonth2, 0)) AS diff
  FROM MyTag t LEFT JOIN detail ON t.id = detail.TagId
 ORDER BY diff DESC, t.name
 LIMIT 100
