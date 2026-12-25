-- Written for mmdbbench from the query's definition (LDBC SNB Interactive v1): LDBC publishes no SurrealQL.
LET $post = IF $m.label = "Post" { $m } ELSE { array::first(($m.{..+collect}->REPLY_OF->message ?? [])[WHERE label = "Post"]) };
LET $forum = array::first($post<-CONTAINER_OF<-forum);
RETURN SELECT key AS forumId, title AS forumTitle, array::first(->HAS_MODERATOR->person.key) AS moderatorId,
  array::first(->HAS_MODERATOR->person.firstName) AS moderatorFirstName, array::first(->HAS_MODERATOR->person.lastName) AS moderatorLastName FROM $forum;
