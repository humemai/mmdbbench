-- rewrite: SurrealQL port: a zombie's likers are read through the has_creator and likes arrows
LET $months = time::year($endDate) * 12 + time::month($endDate) + 1;
LET $zombies = (SELECT VALUE id FROM (
    SELECT id, creationDate, array::len(array::filter(array::flatten([<-has_creator<-post.creationDate, <-has_creator<-comment.creationDate]), |$d| $d < $endDate)) AS n
    FROM array::flatten(SELECT VALUE <-is_part_of<-city<-is_located_in<-person FROM country WHERE name = $country)
    WHERE creationDate < $endDate
) WHERE n < $months - (time::year(creationDate) * 12 + time::month(creationDate)));
RETURN SELECT VALUE [pid, zombieLikes, total, score] FROM (
    SELECT pid, zombieLikes, total, IF total > 0 { <float>zombieLikes / total } ELSE { 0.0 } AS score FROM (
        SELECT record::id(id) AS pid, array::len(likers) AS total, array::len(array::filter(likers, |$l| $l IN $zombies)) AS zombieLikes FROM (
            SELECT id, array::filter(array::flatten([<-has_creator<-post<-likes<-person, <-has_creator<-comment<-likes<-person]), |$l| $l.creationDate < $endDate) AS likers
            FROM $zombies)
    )
) ORDER BY score DESC, pid LIMIT 100;
