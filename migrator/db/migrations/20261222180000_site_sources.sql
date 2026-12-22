-- migrate:up

-- Links t.me/<bot>?start=src_<tag> on the bot's page on GitHub and on its site
insert into attribution_sources (tag) values ('github'), ('site')
on conflict (tag) do nothing;


-- migrate:down

delete from attribution_sources
where tag in ('github', 'site');
