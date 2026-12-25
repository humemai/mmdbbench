-- rewrite: the official Umbra SQL ported to SQLite: the year from the epoch milliseconds
WITH message_count AS (SELECT 0.0 + count(*) AS cnt FROM Message WHERE creationDate < :datetime)
, message_prep AS (
    SELECT CAST(strftime('%Y', creationDate / 1000, 'unixepoch') AS INTEGER) AS messageYear
         , ParentMessageId IS NOT NULL AS isComment
         , CASE WHEN length < 40 THEN 0 WHEN length < 80 THEN 1 WHEN length < 160 THEN 2 ELSE 3 END AS lengthCategory
         , length
      FROM Message
     WHERE creationDate < :datetime AND content IS NOT NULL
)
SELECT messageYear, isComment, lengthCategory, count(*), avg(length), sum(length), count(*) / mc.cnt
  FROM message_prep, message_count mc
 GROUP BY messageYear, isComment, lengthCategory, mc.cnt
 ORDER BY messageYear DESC, isComment ASC, lengthCategory ASC
