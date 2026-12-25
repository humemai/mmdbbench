-- Written for mmdbbench from the query's definition (LDBC SNB Interactive v1): LDBC publishes no SurrealQL.
CREATE $forum SET key = $forumId, label = 'Forum', title = $forumTitle, creationDate = $creationDate RETURN NONE;
RELATE $forum->HAS_MODERATOR->$moderator RETURN NONE;
FOR $t IN $tags { RELATE $forum->HAS_TAG->$t RETURN NONE; };
