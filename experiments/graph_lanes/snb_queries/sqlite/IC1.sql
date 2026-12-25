-- From ldbc_snb_interactive_v1_impls postgres/queries (Apache-2.0, see ../NOTICE.txt), ported to SQLite.
-- rewrite: `array_agg` of arrays is `json_group_array` of `json_array`
select id, p_lastname, min(dist) as dist, p_birthday, p_creationdate, p_gender, p_browserused, p_locationip,
  (select json_group_array(pe_email) from person_email where pe_personid = id),
  (select json_group_array(plang_language) from person_language where plang_personid = id),
  p1.pl_name,
  (select json_group_array(json_array(o2.o_name, pu_classyear, p2.pl_name)) from person_university, organisation o2, place p2
     where pu_personid = id and pu_organisationid = o2.o_organisationid and o2.o_placeid = p2.pl_placeid),
  (select json_group_array(json_array(o3.o_name, pc_workfrom, p3.pl_name)) from person_company, organisation o3, place p3
     where pc_personid = id and pc_organisationid = o3.o_organisationid and o3.o_placeid = p3.pl_placeid)
from (
    select k_person2id as id, 1 as dist from knows, person where k_person1id = :personId and p_personid = k_person2id and p_firstname = :firstName and p_personid != :personId
    union all
    select b.k_person2id, 2 from knows a, knows b, person
    where a.k_person1id = :personId and b.k_person1id = a.k_person2id and p_personid = b.k_person2id and p_firstname = :firstName and p_personid != :personId
    union all
    select c.k_person2id, 3 from knows a, knows b, knows c, person
    where a.k_person1id = :personId and b.k_person1id = a.k_person2id and b.k_person2id = c.k_person1id and p_personid = c.k_person2id
      and p_firstname = :firstName and p_personid != :personId
  ) tmp, person, place p1
where p_personid = id and p_placeid = p1.pl_placeid
group by id, p_lastname, p_birthday, p_creationdate, p_gender, p_browserused, p_locationip, p1.pl_name
order by dist, p_lastname, id
limit 20
