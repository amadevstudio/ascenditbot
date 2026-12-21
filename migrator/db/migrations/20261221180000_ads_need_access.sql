-- migrate:up

-- Everyone writes in the group, but links and reposts need access: the whitelist, or bought (pkg/service/ads.py)
alter table moderated_chats add column ads_need_access boolean not null default false;


-- migrate:down

alter table moderated_chats drop column ads_need_access;
