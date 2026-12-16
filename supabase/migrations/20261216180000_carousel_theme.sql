-- The carousel's own art direction (not the site's dark green and cream): a light, friendly editorial illustration
-- with a warm sky per slide, a ground plane, soft shadows, dot and hatch textures, the recurring character and the
-- little data-block creatures that carry the story.
--   image_settings.carousel_theme  the palette of the code-drawn scenes and of the slide card, as data:
--       ink, paper                 outlines/text and the card
--       skin, hair, jacket, scarf, pants   the recurring character
--       good, bad                  the check and the failure marks
--       blocks                     the data-block creatures (3 or more colors; shuffled per topic)
--       scenes.<name>              sky, glow (near the horizon), ground and the card accent of each drawing:
--                                  cover, problem, turn, flow / schedule / watch (the 1st, 2nd, 3rd "how"),
--                                  lesson, question
--     Colors are "#rrggbb"; a missing or invalid one falls back to the same default in web/lib/posts/theme.ts.
--   image_settings.carousel_style  the AI prompt now describes the same look, so AI and code slides match.
-- See docs/posts.md, section "Carousel".

alter table public.image_settings
  add column carousel_theme jsonb not null default '{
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
}'::jsonb
    check (jsonb_typeof(carousel_theme) = 'object');

-- The AI style of every slide, in the same look as the code drawing. Replaces the old default only where it was
-- not changed by hand.
alter table public.image_settings
  alter column carousel_style set default
    'Friendly editorial illustration for a story carousel, clean flat vector shapes with soft shadows, simple '
    'perspective and a ground plane, subtle dot and hatch textures, rounded dark indigo outlines (#2d2a4a). Light, '
    'warm background in one soft tone (peach, butter, sky blue, mint, aqua or lilac), never dark. Recurring character '
    'in every image: a friendly young data engineer with a round head, short dark curly hair, warm brown skin, round '
    'glasses, a sunny yellow scarf (#ffbe3d), a teal jacket (#2a9d8f) and navy trousers, expressive pose. Recurring '
    'cast: small cube-shaped data blocks with cute faces, in coral, yellow, sky blue, lilac, mint and pink. The scene '
    'fills the upper 65% of a portrait frame; the lower 35% is calm ground or plain background. Scene: {scene}. '
    'Absolutely no text, no letters, no numbers, no logos, no watermarks, no real people.';

update public.image_settings
   set carousel_style = default
 where carousel_style =
    'Flat 2D cartoon illustration in the style of a modern animated explainer, clean vector shapes, soft shading, '
    'no outlines heavier than 4 px. Recurring character in every image: a friendly young data engineer with a round '
    'head, short dark curly hair, warm brown skin, round glasses, a mustard-yellow scarf and a deep green jacket. '
    'Palette only: deep greens #14332a and #1f5e3b, cream #f2efe4, warm yellow #e9c46a, a touch of teal #2c7a74. '
    'The scene fills the upper 60% of a portrait frame; the lower 40% is calm, plain background. Scene: {scene}. '
    'Absolutely no text, no letters, no numbers, no logos, no watermarks, no real people.';
