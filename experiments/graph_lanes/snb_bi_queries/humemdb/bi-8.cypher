// rewrite: no pattern comprehension, `COUNT { }` (0.5.1, 0.6.0), or concatenation of lists of nodes: each score is counted with `OPTIONAL MATCH`, and the persons are those with a score above 0 (the same set as the official union)
MATCH (tag:Tag {name: $tag})
MATCH (person:Person)
OPTIONAL MATCH (tag)<-[interest:HAS_INTEREST]-(person)
WITH tag, person, count(interest) AS interests
OPTIONAL MATCH (tag)<-[:HAS_TAG]-(message:Message)-[:HAS_CREATOR]->(person)
  WHERE $startDate < message.creationDate AND message.creationDate < $endDate
WITH tag, person, interests, count(message) AS messages
WITH tag, person, 100 * interests + messages AS score
WHERE score > 0
OPTIONAL MATCH (person)-[:KNOWS]-(friend:Person)
OPTIONAL MATCH (tag)<-[friendInterest:HAS_INTEREST]-(friend)
WITH tag, person, score, friend, count(friendInterest) AS friendInterests
OPTIONAL MATCH (tag)<-[:HAS_TAG]-(friendMessage:Message)-[:HAS_CREATOR]->(friend)
  WHERE $startDate < friendMessage.creationDate AND friendMessage.creationDate < $endDate
WITH person, score, friend, friendInterests, count(friendMessage) AS friendMessages
WITH person, score, 100 * friendInterests + friendMessages AS friendScore
RETURN
  person.id,
  score,
  sum(friendScore) AS friendsScore
ORDER BY
  score + friendsScore DESC,
  person.id ASC
LIMIT 100
