-- Carousel posts: on some days the draft is a story in 6 to 8 slides (cover, the problem, the turn, how it works,
-- a lesson, a closing question) told through a metaphor ("O Airflow é o maestro da orquestra de dados"). LinkedIn
-- shows a carousel as a document post, so the site makes one PNG per slide and a PDF with all of them.
--   post_settings.carousel_weekdays  which days the draft is a carousel (empty: never, the default)
--   carousel_rules                   checks on the script Claude writes (rows, tuned without a deploy)
--   image_settings.carousel_style    the fixed style of every slide illustration (same character, same palette)
--   posts.format / carousel          'single' or 'carousel', and the script (metaphor + slides)
--   posts.slide_paths / pdf_path     the stored slides and PDF (the cover is also image_path, the list thumbnail)
-- See docs/posts.md, section "Carousel".

-- ---------------------------------------------------------------- which drafts are carousels
-- ISO weekdays (1 = Monday ... 7 = Sunday). Empty = no carousels (default off).
alter table public.post_settings
  add column carousel_weekdays smallint[] not null default '{}'
    check (carousel_weekdays <@ array[1, 2, 3, 4, 5, 6, 7]::smallint[]);

-- ---------------------------------------------------------------- checks on the carousel script
-- kind says which check runs (src/vagas/content/carousel.py); params tune it; label is what the screen shows.
create table public.carousel_rules (
  id       text primary key check (id ~ '^[a-z][a-z0-9_]*$'),
  position integer not null unique,
  kind     text not null check (kind in (
             'slide_count', 'first_kind', 'last_asks_question', 'has_kinds', 'kind_count',
             'caption_max_words', 'caption_max_chars', 'metaphor_max_chars', 'scene_forbidden_words')),
  params   jsonb not null default '{}'::jsonb,
  label    text not null check (length(trim(label)) > 0),
  active   boolean not null default true
);

insert into public.carousel_rules (id, position, kind, params, label) values
  ('slides', 10, 'slide_count', '{"min": 6, "max": 8}', 'Carrossel de 6 a 8 slides'),
  ('cover_first', 20, 'first_kind', '{"kind": "cover"}', 'Começa pela capa'),
  ('question_last', 30, 'last_asks_question', '{"kind": "question"}', 'Último slide faz uma pergunta'),
  ('story_arc', 40, 'has_kinds', '{"kinds": ["problem", "turn", "lesson"]}', 'História: problema, virada e lição'),
  ('how_slides', 50, 'kind_count', '{"kind": "how", "min": 2, "max": 3}', '2 a 3 slides de como funciona'),
  ('caption_words', 60, 'caption_max_words', '{"max": 14}', 'Legendas de até 14 palavras'),
  ('caption_chars', 70, 'caption_max_chars', '{"max": 95}', 'Legendas de até 95 caracteres'),
  ('metaphor', 80, 'metaphor_max_chars', '{"max": 120}', 'Uma metáfora curta'),
  ('scene_clean', 90, 'scene_forbidden_words',
     '{"words": ["text", "letters", "words", "caption", "logo", "logos", "brand", "trademark", "typography", "written", "celebrity", "photo"]}',
     'Cenas sem texto, logo ou pessoa real');

alter table public.carousel_rules enable row level security;
revoke all on public.carousel_rules from anon, authenticated;
grant select on public.carousel_rules to authenticated;
create policy "signed in users read" on public.carousel_rules for select to authenticated using (true);

-- ---------------------------------------------------------------- the style of every slide illustration
-- {scene} is replaced by the slide's scene (written by Claude from the topic, never a field of the profile).
alter table public.image_settings
  add column carousel_style text not null default
    'Flat 2D cartoon illustration in the style of a modern animated explainer, clean vector shapes, soft shading, '
    'no outlines heavier than 4 px. Recurring character in every image: a friendly young data engineer with a round '
    'head, short dark curly hair, warm brown skin, round glasses, a mustard-yellow scarf and a deep green jacket. '
    'Palette only: deep greens #14332a and #1f5e3b, cream #f2efe4, warm yellow #e9c46a, a touch of teal #2c7a74. '
    'The scene fills the upper 60% of a portrait frame; the lower 40% is calm, plain background. Scene: {scene}. '
    'Absolutely no text, no letters, no numbers, no logos, no watermarks, no real people.'
    check (position('{scene}' in carousel_style) > 0);

-- ---------------------------------------------------------------- the post's format and its slides
alter table public.posts
  add column format      text not null default 'single' check (format in ('single', 'carousel')),
  add column carousel    jsonb,     -- {"metaphor", "slides": [{"kind", "caption", "scene"}]}; null for 'single'
  add column slide_paths text[],    -- objects in post-images, in order; slide 1 is also image_path
  add column pdf_path    text,      -- the PDF with every slide, for LinkedIn's document post
  add constraint posts_carousel_script check ((format = 'carousel') = (carousel is not null));

-- the site fills in the slides and the PDF the first time the owner opens a carousel post
grant update (slide_paths, pdf_path) on public.posts to authenticated;

-- ---------------------------------------------------------------- Storage: PDFs too, and room for them
-- A PDF holds 6 to 8 slides of 1080x1350; with AI illustrations each slide PNG can pass 1 MB.
do $$
begin
  if to_regclass('storage.buckets') is null then
    raise notice 'storage schema missing: post-images bucket not changed';
    return;
  end if;
  update storage.buckets
     set allowed_mime_types = array['image/png', 'application/pdf'], file_size_limit = 20971520
   where id = 'post-images';
end $$;
