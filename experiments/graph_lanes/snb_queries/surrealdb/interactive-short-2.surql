-- Written for mmdbbench from the query's definition (LDBC SNB Interactive v1): LDBC publishes no SurrealQL.
LET $newest = (SELECT id, key, content ?? imageFile AS messageContent, creationDate FROM array::flatten($p<-HAS_CREATOR<-message) ORDER BY creationDate DESC, key LIMIT 10);
RETURN ($newest ?? []).map(|$m| {
  LET $post = IF $m.id.label = "Post" { $m.id } ELSE { array::first(($m.id.{..+collect}->REPLY_OF->message ?? [])[WHERE label = "Post"]) };
  LET $a = array::first($post->HAS_CREATOR->person);
  RETURN {messageId: $m.key, messageContent: $m.messageContent, messageCreationDate: $m.creationDate, originalPostId: $post.key,
    originalPostAuthorId: $a.key, originalPostAuthorFirstName: $a.firstName, originalPostAuthorLastName: $a.lastName};
});
