// rewrite: LadybugDB has no second label on a node (`Message` is `Post:Comment`); the best pair of a city is its top score, then the least `person1`, then the least `person2`, for the ordered `collect(...)[0]`
MATCH
  (country1:Country {name: $country1})<-[:IS_PART_OF]-(city1:City)<-[:IS_LOCATED_IN]-(person1:Person),
  (country2:Country {name: $country2})<-[:IS_PART_OF]-(city2:City)<-[:IS_LOCATED_IN]-(person2:Person),
  (person1)-[:KNOWS]-(person2)
OPTIONAL MATCH (person1)<-[:HAS_CREATOR]-(c:Comment)-[:REPLY_OF]->(:Post:Comment)-[:HAS_CREATOR]->(person2)
WITH person1, person2, city1, count(c) AS n1
OPTIONAL MATCH (person1)<-[:HAS_CREATOR]-(m:Post:Comment)<-[:REPLY_OF]-(:Comment)-[:HAS_CREATOR]->(person2)
WITH person1, person2, city1, n1, count(m) AS n2
OPTIONAL MATCH (person1)-[:LIKES]->(m:Post:Comment)-[:HAS_CREATOR]->(person2)
WITH person1, person2, city1, n1, n2, count(m) AS n3
OPTIONAL MATCH (person1)<-[:HAS_CREATOR]-(m:Post:Comment)<-[:LIKES]-(person2)
WITH person1, person2, city1, n1, n2, n3, count(m) AS n4
WITH city1, person1, person2,
  (CASE WHEN n1 = 0 THEN 0 ELSE 4 END) + (CASE WHEN n2 = 0 THEN 0 ELSE 1 END) + (CASE WHEN n3 = 0 THEN 0 ELSE 10 END) + (CASE WHEN n4 = 0 THEN 0 ELSE 1 END) AS score
WITH city1, max(score) AS top, collect([score, person1.id, person2.id]) AS pairs
UNWIND pairs AS pair
WITH city1, top, pair
WHERE pair[1] = top
WITH city1, top, min(pair[2]) AS first, collect(pair) AS pairs
UNWIND pairs AS pair
WITH city1, top, first, pair
WHERE pair[2] = first
WITH city1, top, first, min(pair[3]) AS second
RETURN first AS person1Id, second AS person2Id, city1.name AS cityName, top AS score
ORDER BY score DESC, person1Id ASC, person2Id ASC
LIMIT 100
