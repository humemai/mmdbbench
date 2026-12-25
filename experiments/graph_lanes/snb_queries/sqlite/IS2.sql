-- From ldbc_snb_interactive_v1_impls postgres/queries (Apache-2.0, see ../NOTICE.txt), ported to SQLite.
-- rewrite: ties on the date are broken by ascending message id, as the published answers and the Cypher text do
with recursive cposts as (
    select m_messageid, m_content, m_ps_imagefile, m_creationdate, m_c_replyof, m_creatorid from message
    where m_creatorid = :personId order by m_creationdate desc, m_messageid asc limit 10
), parent(postid, replyof, orig_postid, creator) as (
    select m_messageid, m_c_replyof, m_messageid, m_creatorid from cposts
    union all
    select m_messageid, m_c_replyof, orig_postid, m_creatorid from message, parent where m_messageid = replyof
)
select p1.m_messageid, coalesce(p1.m_ps_imagefile, p1.m_content, ''), p1.m_creationdate, parent.postid, p_personid, p_firstname, p_lastname
from cposts p1, parent, person
where parent.orig_postid = p1.m_messageid and parent.replyof is null and parent.creator = p_personid
order by p1.m_creationdate desc, p1.m_messageid asc
