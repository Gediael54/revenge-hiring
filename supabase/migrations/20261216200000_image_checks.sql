-- Carousel designs on the site (docs/carousel-engine.md, "Code drawing" and "Image re-check"):
--   image_checks                 the limits of the image re-check, as rows (like carousel_rules for the text):
--       kind   size | text_fits | no_overlap | legibility | accents | palette | consistency
--       params the limits of that kind (see web/lib/posts/styles/checks.ts, DEFAULT_CHECKS holds the same rows)
--   image_settings.max_ai_attempts   AI scenes of a slide tried before the code drawing of the same scene
--   posts.publication_title      the title the person gives the publication (PDF title and download name);
--                                null means the script's publication_title
--   posts.image_sets             one image set per style made: {"<style>": {slide_paths, results, passed, ...}}
--   posts.image_style            the style of the set shown
--   perfis.carousel_style        the profile's last choice: the default of the design selector
-- Nothing is drawn before the person presses "Gerar imagens"; downloads appear only for a set that passed.

create table public.image_checks (
  id         text primary key,
  position   int not null,
  kind       text not null check (kind in ('size', 'text_fits', 'no_overlap', 'legibility', 'accents', 'palette', 'consistency')),
  params     jsonb not null default '{}'::jsonb check (jsonb_typeof(params) = 'object'),
  label      text not null,
  active     boolean not null default true
);

insert into public.image_checks (id, position, kind, params, label) values
  ('size', 10, 'size', '{"width": 1080, "height": 1350, "pdf_max_bytes": 104857600}', 'Tamanho 1080 x 1350 e PDF dentro do limite'),
  ('text_fits', 20, 'text_fits',
   '{"safe_margin": 60, "floors": {"title": 48, "caption": 40, "chip": 22, "note": 22, "node": 22, "code": 20, "url": 18, "section": 22}}',
   'Texto dentro da margem e da caixa'),
  ('no_overlap', 30, 'no_overlap', '{}', 'Nada escrito por cima de nada'),
  ('legibility', 40, 'legibility', '{"body": 4.5, "large": 3, "large_px": 24, "max_fail_share": 0.05}', 'Contraste do texto com o fundo'),
  ('accents', 50, 'accents', '{}', 'Texto igual ao roteiro, com acentos'),
  ('palette', 60, 'palette', '{"min_share": 0.55, "tolerance": 60}', 'Cena da IA na paleta do estilo'),
  ('consistency', 70, 'consistency', '{}', 'Mesmo estilo em todos os quadros');

alter table public.image_checks enable row level security;
revoke all on public.image_checks from anon, authenticated;
grant select on public.image_checks to authenticated;
create policy "signed in users read" on public.image_checks for select to authenticated using (true);

alter table public.image_settings
  add column max_ai_attempts int not null default 2 check (max_ai_attempts between 0 and 5);

alter table public.posts
  add column publication_title text check (publication_title is null or char_length(publication_title) between 1 and 120),
  add column image_sets jsonb not null default '{}'::jsonb check (jsonb_typeof(image_sets) = 'object'),
  add column image_style text check (image_style in ('sistema', 'isometrico', 'rabisco', 'diagrama'));
grant update (publication_title, image_sets, image_style) on public.posts to authenticated;

alter table public.perfis
  add column carousel_style text check (carousel_style in ('sistema', 'isometrico', 'rabisco', 'diagrama'));
