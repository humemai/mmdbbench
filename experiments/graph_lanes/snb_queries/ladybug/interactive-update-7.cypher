// From ldbc_snb_interactive_v1_impls cypher/queries (Apache-2.0, see ../NOTICE.txt), changed.
// rewrite: a relationship cannot be created to a label union, so the reply is one statement for a post and one for a comment, in one transaction
MATCH (author:Person {id: $authorPersonId}), (country:Country {id: $countryId})
CREATE (author)<-[:HAS_CREATOR]-(c:Comment {id: $commentId, creationDate: $creationDate, locationIP: $locationIP, browserUsed: $browserUsed, content: $content, length: $length})-[:IS_LOCATED_IN]->(country);
MATCH (c:Comment {id: $commentId}), (m:Post {id: $replyToPostId})
CREATE (c)-[:REPLY_OF]->(m);
MATCH (c:Comment {id: $commentId}), (m:Comment {id: $replyToCommentId})
CREATE (c)-[:REPLY_OF]->(m);
MATCH (c:Comment {id: $commentId})
UNWIND $tagIds AS tagId
MATCH (t:Tag {id: CAST(tagId AS INT64)})
CREATE (c)-[:HAS_TAG]->(t)
