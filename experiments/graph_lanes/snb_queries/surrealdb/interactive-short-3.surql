-- Written for mmdbbench from the query's definition (LDBC SNB Interactive v1): LDBC publishes no SurrealQL.
RETURN SELECT friend.key AS personId, friend.firstName AS firstName, friend.lastName AS lastName, creationDate AS friendshipCreationDate FROM array::concat(
  (SELECT out AS friend, creationDate FROM $p->KNOWS), (SELECT in AS friend, creationDate FROM $p<-KNOWS)) ORDER BY friendshipCreationDate DESC, personId;
