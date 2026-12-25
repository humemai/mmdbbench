-- Written for mmdbbench from the query's definition (LDBC SNB Interactive v1): LDBC publishes no SurrealQL.
RETURN SELECT array::first(->HAS_CREATOR->person.key) AS personId, array::first(->HAS_CREATOR->person.firstName) AS personFirstName, array::first(->HAS_CREATOR->person.lastName) AS personLastName, creationDate AS commentCreationDate, key AS commentId, content AS commentContent
  FROM array::flatten($p<-HAS_CREATOR<-message<-REPLY_OF<-message) ORDER BY commentCreationDate DESC, commentId LIMIT 20;
