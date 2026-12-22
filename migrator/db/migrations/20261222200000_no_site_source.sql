-- migrate:up

-- The bot has no site
delete from attribution_sources where tag = 'site';


-- migrate:down

insert into attribution_sources (tag) values ('site')
on conflict (tag) do nothing;
