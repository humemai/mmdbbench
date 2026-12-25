-- From ldbc_snb_interactive_v1_impls postgres/queries (Apache-2.0, see ../NOTICE.txt), ported to SQLite.
-- rewrite: the root of the reply chain is the row without a parent (the text takes the smallest parent id, which assumes ids grow with time)
with recursive chain(id, parent) as (
    select m_messageid, m_c_replyof from message where m_messageid = :messageId
    union all
    select m_messageid, m_c_replyof from message, chain where m_messageid = chain.parent
)
select f_forumid, f_title, p_personid, p_firstname, p_lastname
from chain, message, forum, person
where chain.parent is null and m_messageid = chain.id and m_ps_forumid = f_forumid and f_moderatorid = p_personid
