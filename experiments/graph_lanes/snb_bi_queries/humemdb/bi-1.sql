-- rewrite: no label predicate in a `WITH` (`message:Comment`, `ext.label_predicate`), so the official statement in SQL: the year is the first four characters of the stored ISO-8601 instant
WITH message AS (
    SELECT creationDate, content, length, 0 AS isComment FROM Post WHERE creationDate < :datetime
    UNION ALL
    SELECT creationDate, content, length, 1 FROM Comment WHERE creationDate < :datetime
), total AS (
    SELECT 0.0 + count(*) AS cnt FROM message
)
SELECT CAST(substr(creationDate, 1, 4) AS INTEGER) AS year
     , isComment
     , CASE WHEN length < 40 THEN 0 WHEN length < 80 THEN 1 WHEN length < 160 THEN 2 ELSE 3 END AS lengthCategory
     , count(*), avg(length), sum(length), count(*) / total.cnt
  FROM message, total
 WHERE content IS NOT NULL
 GROUP BY year, isComment, lengthCategory, total.cnt
 ORDER BY year DESC, isComment, lengthCategory
