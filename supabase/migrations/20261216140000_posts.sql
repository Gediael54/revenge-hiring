-- LinkedIn posts (plan step 6): one draft a day per active profile, text by Claude from a topic picked without AI,
-- image made once and kept in Storage. Rules and settings are data, editable without a deploy:
--   post_settings   daily switch and topic picker windows (read by the robot, src/vagas/content)
--   post_rules      LinkedIn best practices every draft is checked against before it is shown
--   image_models    image models we may call through the Vercel AI Gateway, with their list price
--   image_settings  which image source and model are used, the size and the price cap (read by the site, web/lib/posts)
-- The robot writes posts with the service role; a person reads only the posts of their own profile and may fill in
-- the image columns (the site makes the image the first time the post is opened, see docs/posts.md).

-- ---------------------------------------------------------------- settings of the daily drafts (one row)
create table public.post_settings (
  id                   boolean primary key default true check (id),
  daily_drafts_enabled boolean not null default false,   -- off until the owner turns it on
  jobs_window_days     integer not null default 14 check (jobs_window_days between 1 and 90),
  no_repeat_days       integer not null default 30 check (no_repeat_days between 0 and 365),
  min_jobs             integer not null default 3 check (min_jobs >= 1),       -- fewer matching jobs: no draft
  max_attempts         integer not null default 2 check (max_attempts between 1 and 5)  -- Claude calls per draft
);
insert into public.post_settings default values;

-- ---------------------------------------------------------------- best practices, checked by the robot
-- kind says which check runs (src/vagas/content/rules.py); params tune it; label is what the screen shows.
create table public.post_rules (
  id       text primary key check (id ~ '^[a-z][a-z0-9_]*$'),
  position integer not null unique,
  kind     text not null check (kind in (
             'hook_max_chars', 'max_chars', 'mentions_topic', 'paragraph_max_chars', 'number_or_lesson',
             'ends_with_question', 'hashtag_count', 'no_links')),
  params   jsonb not null default '{}'::jsonb,
  label    text not null check (length(trim(label)) > 0),
  active   boolean not null default true
);

insert into public.post_rules (id, position, kind, params, label) values
  ('hook', 10, 'hook_max_chars', '{"lines": 2, "max": 210}', 'Gancho nas 2 primeiras linhas'),
  ('one_idea_topic', 20, 'mentions_topic', '{}', 'Uma ideia: fala do tema'),
  ('one_idea_length', 30, 'max_chars', '{"max": 1300}', 'Uma ideia: até 1.300 caracteres'),
  ('short_paragraphs', 40, 'paragraph_max_chars', '{"max": 280}', 'Parágrafos curtos'),
  ('number_or_lesson', 50, 'number_or_lesson',
     '{"lesson_words": ["aprendi", "lição", "aprendizado", "descobri", "percebi"]}', 'Número concreto ou lição'),
  ('question_at_end', 60, 'ends_with_question', '{}', 'Termina com uma pergunta'),
  ('hashtags', 70, 'hashtag_count', '{"min": 3, "max": 5}', '3 a 5 hashtags'),
  ('no_links', 80, 'no_links', '{}', 'Sem link externo');

-- ---------------------------------------------------------------- image models and the chosen one
-- Black Forest Labs (FLUX) and xAI (Grok Imagine) are refused on purpose: their terms forbid removing AI markings
-- (FLUX) or the visible watermark (Grok), and the posts carry no "AI-generated" label (owner's decision, 2026-12-16).
create table public.image_models (
  id             text primary key check (id ~ '^[a-z0-9-]+/[a-z0-9.-]+$' and id !~ '^(bfl|spacexai)/'),
  provider       text not null default 'vercel_ai_gateway' check (provider in ('vercel_ai_gateway')),
  price_usd      numeric(8, 4) not null check (price_usd >= 0),   -- list price of one image at our size
  request_params jsonb not null default '{}'::jsonb,              -- extra body fields for /v1/images/generations
  notes          text not null default ''
);

insert into public.image_models (id, price_usd, request_params, notes) values
  ('bytedance/seedream-5.5', 0.02, '{"size": "1440x1800", "watermark": false}',
     'US$ 0,02 até 2,6 MP (gateway, 2026-12-16); watermark false: sem a marca visível da ByteDance'),
  ('recraft/recraft-v4.1-flash-v2', 0.007, '{"size": "1024x1280"}', 'o mais barato do teste'),
  ('meta/muse-image-1.0', 0.01, '{"size": "1024x1280"}', 'termos de marcação não verificados');

create table public.image_settings (
  id             boolean primary key default true check (id),
  source         text not null default 'code' check (source in ('ai', 'code')),  -- 'code': no AI call at all
  model_id       text not null default 'bytedance/seedream-5.5' references public.image_models (id),
  width          integer not null default 1080 check (width between 320 and 2400),
  height         integer not null default 1350 check (height between 320 and 2400),
  price_cap_usd  numeric(8, 4) not null default 0.05 check (price_cap_usd >= 0),  -- above it: code background
  -- {topic} is replaced by the post topic only; never a field of the profile (no personal data to image models)
  prompt_template text not null default
    'Flat editorial illustration about {topic} in software and data work: abstract shapes, servers, flows and '
    'charts as metaphors. Deep green, teal, warm yellow and cream palette. Calm, clean, lots of empty space in the '
    'top half. Absolutely no text, no letters, no numbers, no logos, no watermarks, no people''s faces.'
    check (position('{topic}' in prompt_template) > 0),
  code_style     text not null default 'shapes' check (code_style in ('shapes', 'chart'))
);
insert into public.image_settings default values;

-- ---------------------------------------------------------------- posts
create table public.posts (
  id               bigint generated always as identity primary key,
  perfil_id        uuid not null references public.perfis (id) on delete cascade,
  created_on       date not null default current_date,
  topic_key        text not null check (length(topic_key) > 0),
  topic_label      text not null check (length(topic_label) > 0),
  reasons          jsonb not null default '[]'::jsonb,   -- ["Pedida em 12 de 40 vagas (30%)", ...]: chips
  stats            jsonb not null default '[]'::jsonb,   -- [{"label": "Airflow", "share": 0.3}]: the chart background
  title            text not null check (length(title) between 1 and 120),   -- written on the image
  subtitle         text not null default '',                                 -- the number on the image
  body             text not null check (length(body) > 0),                   -- text to copy, hashtags included
  rule_results     jsonb not null default '[]'::jsonb,   -- [{"id", "label", "passed"}]
  status           text not null default 'draft' check (status in ('draft', 'rejected')),
  image_path       text,                                  -- object in the post-images bucket; new name on change
  image_source     text check (image_source in ('ai', 'code')),
  image_model      text not null default '',
  image_cost_usd   numeric(8, 4),
  image_error      text not null default '',
  image_width      integer,
  image_height     integer,
  image_claimed_at timestamptz,                           -- a request is making the image (avoids paying twice)
  image_created_at timestamptz,
  created_at       timestamptz not null default now(),
  unique (perfil_id, created_on)
);
create index posts_perfil_created on public.posts (perfil_id, created_on desc);

-- ---------------------------------------------------------------- RLS and privileges
do $$
declare t text;
begin
  foreach t in array array['post_settings', 'post_rules', 'image_models', 'image_settings'] loop
    execute format('alter table public.%I enable row level security', t);
    execute format('revoke all on public.%I from anon, authenticated', t);
    execute format('grant select on public.%I to authenticated', t);
    execute format('create policy "signed in users read" on public.%I for select to authenticated using (true)', t);
  end loop;
end $$;

alter table public.posts enable row level security;
revoke all on public.posts from anon, authenticated;
grant select on public.posts to authenticated;
-- the site fills in the image the first time the owner opens the post; nothing else is writable
grant update (image_path, image_source, image_model, image_cost_usd, image_error, image_width, image_height,
              image_claimed_at, image_created_at) on public.posts to authenticated;

create policy "posts: owner of the profile reads" on public.posts for select to authenticated
  using (exists (select 1 from public.perfis p where p.id = perfil_id and p.dono = (select auth.uid())));
create policy "posts: owner of the profile fills the image" on public.posts for update to authenticated
  using (exists (select 1 from public.perfis p where p.id = perfil_id and p.dono = (select auth.uid())))
  with check (exists (select 1 from public.perfis p where p.id = perfil_id and p.dono = (select auth.uid())));

-- ---------------------------------------------------------------- Storage: post-images bucket
-- Public read so the CDN and next/image serve it with a long cache; names are <profile id>/<post id>-<random>.png,
-- and the image carries only the topic title (no contact data). Written once: no update or delete policy.
-- Skipped where the storage service is not running (the CI database starts without it).
do $$
begin
  if to_regclass('storage.buckets') is null then
    raise notice 'storage schema missing: post-images bucket not created';
    return;
  end if;
  insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
    values ('post-images', 'post-images', true, 5242880, array['image/png'])
    on conflict (id) do nothing;
  execute $p$
    create policy "post-images: owner uploads into the profile folder" on storage.objects for insert
      to authenticated
      with check (
        bucket_id = 'post-images'
        and (storage.foldername(name))[1] in (select p.id::text from public.perfis p where p.dono = (select auth.uid()))
      )
  $p$;
end $$;
