-- rewrite: SurrealQL port: triangles as the intersection of the neighbour lists of the two ends of each friendship, a < b < c
LET $people = array::flatten(SELECT VALUE <-is_part_of<-city<-is_located_in<-person FROM country WHERE name = $country);
LET $edges = (SELECT in AS a, out AS b FROM array::flatten($people->knows)
    WHERE creationDate >= $startDate AND creationDate <= $endDate AND in < out AND $country IN out->is_located_in->city->is_part_of->country.name);
LET $adj = object::from_entries((SELECT VALUE [<string>a, bs] FROM (SELECT a, array::group(b) AS bs FROM $edges GROUP BY a)));
RETURN [[math::sum(SELECT VALUE array::len(array::intersect($adj[<string>a], $adj[<string>b] ?? [])) FROM $edges)]];
