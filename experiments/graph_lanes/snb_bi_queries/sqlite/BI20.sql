-- rewrite: SQLite cannot state the official recursive text: the official edge weights (`dml/precomp`) in SQL, the shortest paths by Dijkstra in Python
SELECT a.PersonId, b.PersonId, min(abs(a.classYear - b.classYear)) + 1
  FROM Person_studyAt_University a
  JOIN Person_studyAt_University b ON b.UniversityId = a.UniversityId
  JOIN Person_knows_Person k ON k.Person1Id = a.PersonId AND k.Person2Id = b.PersonId
 GROUP BY a.PersonId, b.PersonId
