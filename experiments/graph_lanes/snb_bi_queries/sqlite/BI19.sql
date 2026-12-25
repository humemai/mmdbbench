-- rewrite: SQLite cannot state the official recursive text: the official edge weights (`dml/precomp`) in SQL, the shortest paths by Dijkstra in Python
WITH w AS (
    SELECT min(m1.CreatorPersonId, m2.CreatorPersonId) AS src, max(m1.CreatorPersonId, m2.CreatorPersonId) AS dst, count(*) AS n
      FROM Message m1
      JOIN Message m2 ON m1.ParentMessageId = m2.MessageId
      JOIN Person_knows_Person k ON k.Person1Id = m1.CreatorPersonId AND k.Person2Id = m2.CreatorPersonId
     GROUP BY 1, 2
), u AS (
    SELECT src, dst, max(CAST(round(40 - sqrt(n)) AS INTEGER), 1) AS w FROM w
)
SELECT src, dst, w FROM u UNION ALL SELECT dst, src, w FROM u
