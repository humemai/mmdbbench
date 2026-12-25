// rewrite: no pattern comprehension: every score is counted with `OPTIONAL MATCH`, for the person and again for each friend
MATCH (tag:Tag {name: $tag}), (person:Person)
OPTIONAL MATCH (tag)<-[interest:HAS_INTEREST]-(person)
WITH tag, person, count(interest) AS interested
OPTIONAL MATCH (tag)<-[:HAS_TAG]-(message:Post:Comment)-[:HAS_CREATOR]->(person)
WHERE $startDate < message.creationDate AND message.creationDate < $endDate
WITH tag, person, interested, count(message) AS messages
WITH tag, person, 100 * interested + messages AS score
WHERE score > 0
OPTIONAL MATCH (person)-[:KNOWS]-(friend:Person)
OPTIONAL MATCH (tag)<-[interest:HAS_INTEREST]-(friend)
WITH tag, person, score, friend, count(interest) AS interested
OPTIONAL MATCH (tag)<-[:HAS_TAG]-(message:Post:Comment)-[:HAS_CREATOR]->(friend)
WHERE $startDate < message.creationDate AND message.creationDate < $endDate
WITH person, score, friend, interested, count(message) AS messages
WITH person, score, friend, 100 * interested + messages AS friendScore
WITH person, score, sum(friendScore) AS friendsScore
RETURN person.id AS personId, score, friendsScore
ORDER BY score + friendsScore DESC, personId ASC
LIMIT 100
