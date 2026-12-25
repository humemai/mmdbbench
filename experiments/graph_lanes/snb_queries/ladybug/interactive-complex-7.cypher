// From ldbc_snb_interactive_v1_impls cypher/queries (Apache-2.0, see ../NOTICE.txt), changed.
// rewrite: LadybugDB has no second label on a node (`Message` is `Post:Comment`) and orders inside `WITH` only with a limit, so the latest like is a maximum, then the smallest message id
MATCH (person:Person {id: $personId})<-[:HAS_CREATOR]-(:Post:Comment)<-[like:LIKES]-(liker:Person)
WITH person, liker, max(like.creationDate) AS likeTime
MATCH (person)<-[:HAS_CREATOR]-(message:Post:Comment)<-[like:LIKES]-(liker)
WHERE like.creationDate = likeTime
WITH person, liker, likeTime, min(message.id) AS messageId
MATCH (message:Post:Comment {id: messageId})
RETURN
    liker.id AS personId,
    liker.firstName AS personFirstName,
    liker.lastName AS personLastName,
    likeTime AS likeCreationDate,
    message.id AS commentOrPostId,
    coalesce(message.content, message.imageFile) AS commentOrPostContent,
    CAST(floor(floor(CAST(likeTime - message.creationDate AS DOUBLE) / 1000.0) / 60.0) AS INT64) AS minutesLatency,
    NOT EXISTS { MATCH (liker)-[:KNOWS]-(person) } AS isNew
ORDER BY
    likeCreationDate DESC,
    personId ASC
LIMIT 20
