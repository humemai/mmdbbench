-- rewrite: the official Umbra SQL ported to SQLite: a post is the root message of its thread
WITH MPP AS (
    SELECT RootPostId, count(*) AS MessageCount FROM Message WHERE creationDate BETWEEN :startDate AND :endDate GROUP BY RootPostId
)
SELECT Person.id, Person.firstName, Person.lastName, count(Post.MessageId) AS threadCount, sum(MPP.MessageCount) AS messageCount
  FROM MPP
  JOIN Message Post ON Post.MessageId = MPP.RootPostId
  JOIN Person ON Person.id = Post.CreatorPersonId
 WHERE Post.creationDate BETWEEN :startDate AND :endDate
 GROUP BY Person.id, Person.firstName, Person.lastName
 ORDER BY messageCount DESC, Person.id
 LIMIT 100
