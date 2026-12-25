// rewrite: LadybugDB has no second label on a node (`Message` is `Post:Comment`), `date_part` for `.year`, and the zombies are a list of ids (LadybugDB does not compare nodes in a list)
MATCH (country:Country {name: $country})<-[:IS_PART_OF]-(:City)<-[:IS_LOCATED_IN]-(zombie:Person)
WHERE zombie.creationDate < $endDate
OPTIONAL MATCH (zombie)<-[:HAS_CREATOR]-(message:Post:Comment)
WHERE message.creationDate < $endDate
WITH zombie, count(message) AS messageCount
WITH zombie, messageCount,
  12 * (date_part('year', $endDate) - date_part('year', zombie.creationDate)) + (date_part('month', $endDate) - date_part('month', zombie.creationDate)) + 1 AS months
WHERE messageCount < months
WITH collect(zombie.id) AS zombies
UNWIND zombies AS zombieId
MATCH (zombie:Person {id: zombieId})
OPTIONAL MATCH (zombie)<-[:HAS_CREATOR]-(:Post:Comment)<-[:LIKES]-(liker:Person)
WITH zombie,
  sum(CASE WHEN liker.id IN zombies THEN 1 ELSE 0 END) AS zombieLikeCount,
  sum(CASE WHEN liker.creationDate < $endDate THEN 1 ELSE 0 END) AS totalLikeCount
RETURN
  zombie.id AS zombieId, zombieLikeCount, totalLikeCount,
  CASE WHEN totalLikeCount = 0 THEN 0.0 ELSE CAST(zombieLikeCount AS DOUBLE) / totalLikeCount END AS zombieScore
ORDER BY zombieScore DESC, zombieId ASC
LIMIT 100
