-- migrate:up

-- Links t.me/<bot>?start=src_<tag> for the articles and catalogues the bot is listed in
insert into attribution_sources (tag) values
    ('devto'), ('habr'), ('vc'), ('archive'), ('radar'), ('toptg'), ('botcat'), ('news')
on conflict (tag) do nothing;


-- migrate:down

delete from attribution_sources
where tag in ('devto', 'habr', 'vc', 'archive', 'radar', 'toptg', 'botcat', 'news');
