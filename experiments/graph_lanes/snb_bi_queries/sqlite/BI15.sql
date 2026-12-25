-- rewrite: SQLite cannot state the official recursive text: the official edge weights in SQL, the shortest path by Dijkstra in Python
WITH mm AS (
    SELECT min(msg.CreatorPersonId, reply.CreatorPersonId) AS src, max(msg.CreatorPersonId, reply.CreatorPersonId) AS dst
         , sum(CASE WHEN msg.ParentMessageId IS NULL THEN 10 ELSE 5 END) AS w
      FROM Forum f
      JOIN Message msg ON msg.ContainerForumId = f.id
      JOIN Message reply ON reply.ParentMessageId = msg.MessageId
      JOIN Person_knows_Person pp ON pp.Person1Id = msg.CreatorPersonId AND pp.Person2Id = reply.CreatorPersonId
     WHERE f.creationDate BETWEEN :startDate AND :endDate
     GROUP BY 1, 2
)
SELECT pp.Person1Id, pp.Person2Id, 10.0 / (coalesce(mm.w, 0) + 10)
  FROM Person_knows_Person pp
  LEFT JOIN mm ON min(pp.Person1Id, pp.Person2Id) = mm.src AND max(pp.Person1Id, pp.Person2Id) = mm.dst
