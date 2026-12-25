-- rewrite: SurrealQL port: replies through the incoming reply arrows, the tag test on each reply
LET $t = (SELECT VALUE id FROM tag WHERE name = $tag)[0];
LET $messages = array::flatten([$t<-has_tag<-post, $t<-has_tag<-comment]);
LET $replies = array::filter(array::flatten($messages<-reply_of<-comment), |$c| $t NOTINSIDE $c->has_tag->tag);
RETURN SELECT VALUE [name, n] FROM (
    SELECT name, count() AS n FROM (SELECT ->has_tag->tag.name AS name FROM $replies SPLIT name)
    WHERE type::is_string(name) GROUP BY name
) ORDER BY n DESC, name LIMIT 100;
