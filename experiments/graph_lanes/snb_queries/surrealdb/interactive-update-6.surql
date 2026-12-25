-- Written for mmdbbench from the query's definition (LDBC SNB Interactive v1): LDBC publishes no SurrealQL.
CREATE $m SET key = $postId, label = 'Post', creationDate = $creationDate, locationIP = $locationIP, browserUsed = $browserUsed, language = $language, content = IF $content = '' { NONE } ELSE { $content }, imageFile = IF $imageFile = '' { NONE } ELSE { $imageFile }, length = $length RETURN NONE;
RELATE $m->HAS_CREATOR->$author RETURN NONE;
RELATE $forum->CONTAINER_OF->$m RETURN NONE;
RELATE $m->IS_LOCATED_IN->$country RETURN NONE;
FOR $t IN $tags { RELATE $m->HAS_TAG->$t RETURN NONE; };
