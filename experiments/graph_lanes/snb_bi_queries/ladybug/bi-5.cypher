// rewrite: LadybugDB has no second label on a node (`Message` is `Post:Comment`)
MATCH (tag:Tag {name: $tag})<-[:HAS_TAG]-(message:Post:Comment)-[:HAS_CREATOR]->(person:Person)
OPTIONAL MATCH (message)<-[likes:LIKES]-(:Person)
WITH person, message, count(likes) AS likes
OPTIONAL MATCH (message)<-[:REPLY_OF]-(reply:Comment)
WITH person, message, likes, count(reply) AS replies
WITH person, count(message) AS messageCount, sum(likes) AS likeCount, sum(replies) AS replyCount
RETURN person.id AS personId, replyCount, likeCount, messageCount, messageCount + 2 * replyCount + 10 * likeCount AS score
ORDER BY score DESC, personId ASC
LIMIT 100
