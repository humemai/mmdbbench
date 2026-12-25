-- Written for mmdbbench from the query's definition (LDBC SNB Interactive v1): LDBC publishes no SurrealQL.
RETURN SELECT content ?? imageFile AS messageContent, creationDate AS messageCreationDate FROM $m;
