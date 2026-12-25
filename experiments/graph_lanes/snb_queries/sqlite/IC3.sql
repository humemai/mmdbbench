-- From ldbc_snb_interactive_v1_impls postgres/queries (Apache-2.0, see ../NOTICE.txt), ported to SQLite.
-- rewrite: the date interval is the integer `:endDate`
select p_personid, p_firstname, p_lastname, ct1, ct2, total
from (select k_person2id from knows where k_person1id = :personId
   union
   select k2.k_person2id from knows k1, knows k2
   where k1.k_person1id = :personId and k1.k_person2id = k2.k_person1id and k2.k_person2id <> :personId) f, person, place p1, place p2,
 (select chn.c as c, ct1, ct2, ct1 + ct2 as total from
   (select m_creatorid as c, count(*) as ct1 from message, place
      where m_locationid = pl_placeid and pl_name = :countryXName and m_creationdate >= :startDate and m_creationdate < :endDate group by m_creatorid) chn,
   (select m_creatorid as c, count(*) as ct2 from message, place
      where m_locationid = pl_placeid and pl_name = :countryYName and m_creationdate >= :startDate and m_creationdate < :endDate group by m_creatorid) ind
  where chn.c = ind.c) cpc
where f.k_person2id = p_personid and p_placeid = p1.pl_placeid and p1.pl_containerplaceid = p2.pl_placeid
  and p2.pl_name <> :countryXName and p2.pl_name <> :countryYName and f.k_person2id = cpc.c
order by total desc, p_personid asc
limit 20
