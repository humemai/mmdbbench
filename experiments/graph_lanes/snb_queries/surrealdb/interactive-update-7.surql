-- Written for mmdbbench from the query's definition (LDBC SNB Interactive v1): LDBC publishes no SurrealQL.
CREATE $m SET key = $commentId, label = 'Comment', creationDate = $creationDate, locationIP = $locationIP, browserUsed = $browserUsed, content = $content, length = $length RETURN NONE;
RELATE $m->HAS_CREATOR->$author RETURN NONE;
RELATE $m->REPLY_OF->$parent RETURN NONE;
RELATE $m->IS_LOCATED_IN->$country RETURN NONE;
FOR $t IN $tags { RELATE $m->HAS_TAG->$t RETURN NONE; };
