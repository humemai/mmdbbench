-- Written for mmdbbench from the query's definition (LDBC SNB Interactive v1): LDBC publishes no SurrealQL.
LET $author = array::first($m->HAS_CREATOR->person);
LET $known = array::concat($author->KNOWS->person ?? [], $author<-KNOWS<-person ?? []);
LET $rows = (SELECT key AS commentId, content AS commentContent, creationDate AS commentCreationDate, array::first(->HAS_CREATOR->person) AS by FROM $m<-REPLY_OF<-message);
RETURN SELECT commentId, commentContent, commentCreationDate, by.key AS replyAuthorId, by.firstName AS replyAuthorFirstName, by.lastName AS replyAuthorLastName,
  by IN $known AS isReplyAuthorKnowsOriginalMessageAuthor FROM $rows ORDER BY commentCreationDate DESC, replyAuthorId;
