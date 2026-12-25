-- rewrite: SurrealQL port: a thread is the recursive path {..+collect+inclusive} over the reply arrows
LET $forums = array::flatten(SELECT VALUE <-is_part_of<-city<-is_located_in<-person<-has_moderator<-forum FROM country WHERE name = $country);
LET $tags = array::flatten(SELECT VALUE <-has_type<-tag FROM tagclass WHERE name = $tagClass);
RETURN SELECT VALUE [fid, title, created, moderator, n] FROM (
    SELECT fid, title, created, moderator, n FROM (
        SELECT record::id(id) AS fid, title, creationDate AS created, record::id((->has_moderator->person)[0]) AS moderator,
               array::len(array::filter(
                   array::flatten(SELECT VALUE @.{..+collect+inclusive}<-reply_of<-comment FROM $parent.id->container_of->post),
                   |$m| array::len(array::intersect($m->has_tag->tag, $tags)) > 0)) AS n
        FROM $forums
    ) WHERE n > 0
) ORDER BY n DESC, fid LIMIT 20;
