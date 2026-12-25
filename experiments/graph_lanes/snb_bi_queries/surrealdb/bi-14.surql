-- rewrite: SurrealQL port: the four interaction sets are read from the person of the first country, one row per friendship into the second
LET $mine = array::flatten(SELECT VALUE <-is_part_of<-city<-is_located_in<-person FROM country WHERE name = $country1);
LET $pairs = (SELECT * FROM (
    SELECT id AS a, (->is_located_in->city)[0] AS city,
        array::filter(->knows->person, |$b| $country2 IN $b->is_located_in->city->is_part_of->country.name) AS b,
        array::flatten(<-has_creator<-comment->reply_of->(post, comment)->has_creator->person) AS replied,
        array::flatten(array::flatten([<-has_creator<-post<-reply_of<-comment->has_creator->person, <-has_creator<-comment<-reply_of<-comment->has_creator->person])) AS repliedBy,
        array::flatten(->likes->(post, comment)->has_creator->person) AS liked,
        array::flatten(array::flatten([<-has_creator<-post<-likes<-person, <-has_creator<-comment<-likes<-person])) AS likedBy
    FROM $mine
) SPLIT b);
LET $scored = (SELECT city, record::id(a) AS a, record::id(b) AS b,
        (IF b IN replied { 4 } ELSE { 0 }) + (IF b IN repliedBy { 1 } ELSE { 0 }) + (IF b IN liked { 10 } ELSE { 0 }) + (IF b IN likedBy { 1 } ELSE { 0 }) AS score
    FROM $pairs WHERE type::is_record(b));
LET $best = (SELECT VALUE (SELECT a, b, city.name AS name, score FROM $scored WHERE city = $parent.city ORDER BY score DESC, a, b LIMIT 1)[0]
    FROM (SELECT city FROM $scored GROUP BY city));
RETURN SELECT VALUE [a, b, name, score] FROM $best ORDER BY score DESC, a, b LIMIT 100;
