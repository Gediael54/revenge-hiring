-- The carousel message becomes part of the illustration: the caption is display type set in a calm area of the
-- scene (or a speech bubble out of the character), and the real terms behind the metaphor are pinned to the objects
-- of the drawing ("partitura" -> "DAG"), with a "metáfora -> termo real" cheat-sheet on the last slide.
--   carousel_rules                      four new kinds for the script's new fields (posts.carousel.slides[]):
--       terms      [{"metaphor", "term"}]  the real terms of the slide, pinned to the drawing in order
--       highlight  "words"                 copied from the caption, drawn in the slide's accent color
--   image_settings.carousel_theme       caption_layout: 'integrated' (default) or 'card' (the caption card of before)
--   image_settings.carousel_style       the AI style now asks for a calm, empty top area for the text
-- See docs/posts.md, section "Carousel".

-- ---------------------------------------------------------------- checks on the new fields
alter table public.carousel_rules drop constraint carousel_rules_kind_check;
alter table public.carousel_rules add constraint carousel_rules_kind_check check (kind in (
  'slide_count', 'first_kind', 'last_asks_question', 'has_kinds', 'kind_count',
  'caption_max_words', 'caption_max_chars', 'metaphor_max_chars', 'scene_forbidden_words',
  'terms_max_per_slide', 'term_max_chars', 'kinds_have_terms', 'highlight_in_caption'));

insert into public.carousel_rules (id, position, kind, params, label) values
  ('terms_per_slide', 100, 'terms_max_per_slide', '{"max": 3}', 'Até 3 termos reais por slide'),
  ('term_chars', 110, 'term_max_chars', '{"max": 16}', 'Metáfora e termo de até 16 caracteres'),
  ('how_terms', 120, 'kinds_have_terms', '{"kinds": ["how"]}', 'Cada "como funciona" mostra o termo real'),
  ('highlight', 130, 'highlight_in_caption', '{"max_words": 4}', 'Destaque de até 4 palavras da legenda');

-- ---------------------------------------------------------------- where the caption goes
alter table public.image_settings
  alter column carousel_theme set default '{
  "caption_layout": "integrated",
  "ink": "#2d2a4a", "paper": "#fffdf8", "skin": "#c98a5a", "hair": "#2b1d16", "jacket": "#2a9d8f", "scarf": "#ffbe3d", "pants": "#3e3b6b", "good": "#2fb67c", "bad": "#ef5a4c",
  "blocks": ["#ff8a65", "#ffc94a", "#5fb7f5", "#9d84f0", "#4cc79a", "#ff9fc0"],
  "scenes": {
    "cover": {"sky": "#ffd9bf", "glow": "#fff1e4", "ground": "#f2a98a", "accent": "#d9583a"},
    "problem": {"sky": "#cfc9e8", "glow": "#ebe8f6", "ground": "#aca3d3", "accent": "#6a52c9"},
    "turn": {"sky": "#ffeca8", "glow": "#fffaea", "ground": "#f0cc6c", "accent": "#a86a00"},
    "flow": {"sky": "#cde7ff", "glow": "#f0f8ff", "ground": "#9fcbeb", "accent": "#2368c4"},
    "schedule": {"sky": "#ffd3c9", "glow": "#fff2e6", "ground": "#f3ac9c", "accent": "#c4462f"},
    "watch": {"sky": "#cdf0de", "glow": "#f0fbf5", "ground": "#93d6b4", "accent": "#16805a"},
    "lesson": {"sky": "#cdeef2", "glow": "#f1fbfc", "ground": "#8fd0d8", "accent": "#127482"},
    "question": {"sky": "#e2dbff", "glow": "#f7f5ff", "ground": "#bdb1f0", "accent": "#5a3fc8"}
  }
}'::jsonb;

update public.image_settings
   set carousel_theme = jsonb_build_object('caption_layout', 'integrated') || carousel_theme
 where not carousel_theme ? 'caption_layout';

-- ---------------------------------------------------------------- the AI style leaves room for the text
-- Replaces the previous default only where it was not changed by hand.
alter table public.image_settings
  alter column carousel_style set default
    'Friendly editorial illustration for a story carousel, clean flat vector shapes with soft shadows, simple '
    'perspective and a ground plane, subtle dot and hatch textures, rounded dark indigo outlines (#2d2a4a). Light, '
    'warm background in one soft tone (peach, butter, sky blue, mint, aqua or lilac), never dark. Recurring character '
    'in every image: a friendly young data engineer with a round head, short dark curly hair, warm brown skin, round '
    'glasses, a sunny yellow scarf (#ffbe3d), a teal jacket (#2a9d8f) and navy trousers, expressive pose. Recurring '
    'cast: small cube-shaped data blocks with cute faces, in coral, yellow, sky blue, lilac, mint and pink. '
    'Composition: the top 38% of the portrait frame is calm, empty, evenly lit sky in the background tone, with '
    'nothing in it (no objects, no clouds, no shapes), because a headline is set there later; the whole scene sits in '
    'the lower 62%, the character and the main object clearly visible. Scene: {scene}. '
    'Absolutely no text, no letters, no numbers, no labels, no logos, no watermarks, no real people.';

update public.image_settings
   set carousel_style = default
 where carousel_style =
    'Friendly editorial illustration for a story carousel, clean flat vector shapes with soft shadows, simple '
    'perspective and a ground plane, subtle dot and hatch textures, rounded dark indigo outlines (#2d2a4a). Light, '
    'warm background in one soft tone (peach, butter, sky blue, mint, aqua or lilac), never dark. Recurring character '
    'in every image: a friendly young data engineer with a round head, short dark curly hair, warm brown skin, round '
    'glasses, a sunny yellow scarf (#ffbe3d), a teal jacket (#2a9d8f) and navy trousers, expressive pose. Recurring '
    'cast: small cube-shaped data blocks with cute faces, in coral, yellow, sky blue, lilac, mint and pink. The scene '
    'fills the upper 65% of a portrait frame; the lower 35% is calm ground or plain background. Scene: {scene}. '
    'Absolutely no text, no letters, no numbers, no logos, no watermarks, no real people.';
