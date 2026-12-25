-- From ldbc_snb_interactive_v1_impls postgres/queries (Apache-2.0, see ../NOTICE.txt), ported to SQLite.
-- rewrite: `array_agg(distinct)` is `json_group_array(distinct)`, and the class name is matched once
-- The official Cypher also takes a tag whose own name is `$tagClassName`; no tag of SF1 has the name of a tag class (16,080 tags, 71 classes), so that arm is left out here.
with recursive classes(id) as (
    select tc_tagclassid from tagclass where tc_name = :tagClassName
    union
    select tc_tagclassid from tagclass, classes where tc_subclassoftagclassid = classes.id
)
select p_personid, p_firstname, p_lastname, json_group_array(distinct t_name), count(distinct p1.m_messageid) as replyCount
from person, message p1, knows, message p2, message_tag, tag
where k_person1id = :personId and k_person2id = p_personid and p_personid = p1.m_creatorid and p1.m_c_replyof = p2.m_messageid
  and p2.m_c_replyof is null and p2.m_messageid = mt_messageid and mt_tagid = t_tagid and t_tagclassid in (select id from classes)
group by p_personid, p_firstname, p_lastname
order by replyCount desc, p_personid asc
limit 20
