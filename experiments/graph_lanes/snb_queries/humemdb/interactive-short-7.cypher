// From ldbc_snb_interactive_v1_impls cypher/queries (Apache-2.0, see ../NOTICE.txt), changed.
// rewrite: `CASE r WHEN null` tests `r IS NOT NULL`; the message's author is matched before the `OPTIONAL MATCH`, since as one chain inside it a call ran for more than 20 s
// From ldbc_snb_interactive_v1_impls cypher/queries (Apache-2.0, see ../NOTICE.txt), changed.
// rewrite: `CASE r WHEN null` compares with `=` and never matches, so every reply author came out as knowing the original author; the published answers say otherwise
// IS7. Replies of a message
MATCH (m:Message {id: $messageId })<-[:REPLY_OF]-(c:Comment)-[:HAS_CREATOR]->(p:Person), (m)-[:HAS_CREATOR]->(a:Person)
    OPTIONAL MATCH (a)-[r:KNOWS]-(p)
    RETURN c.id AS commentId,
        c.content AS commentContent,
        c.creationDate AS commentCreationDate,
        p.id AS replyAuthorId,
        p.firstName AS replyAuthorFirstName,
        p.lastName AS replyAuthorLastName,
        r IS NOT NULL AS replyAuthorKnowsOriginalMessageAuthor
    ORDER BY commentCreationDate DESC, replyAuthorId
