# Carousel engine: contracts, deterministic path and tests (spec, 2026-12-16)

Goal: the engine works **without any AI**. AI is an optional helper at two points (writing the script, illustrating
the scene); every stage has a deterministic path that alone produces a publishable carousel, and the same input
always gives the same output, byte for byte. Content decisions are in `docs/content-direction.md`; the approved
image styles are the prototype board "Estilos de arte" and the study code in `web/scripts/style-study/`.

## Pipeline

```
1 topic        jobs + profile focus            -> Topic            (built, deterministic)
2 problems     Stack Overflow / repos / jobs / profile -> Problem[] (to build)
3 solution     official documentation pages    -> Tip              (to build)
4 script       Tip                             -> Script           (template; Claude optional)
5 checks       Script + rules tables           -> RuleResult[]     (built for the story script; extend)
6 render       Script + Style (picked by the person) -> Slide PNG[] + PDF (styles to port)
7 store        PNGs + PDF                      -> post-images bucket, immutable names (built)
```

## The flow the person sees (decided 2026-12-16)

1. **Analyse the content:** the engine picks the topic and finds the problems and the documented fix (stages 1-3).
2. **Generate the story:** the script of the slides (stage 4), shown as text on the post screen.
3. **Images from the story:** on the post screen there are two controls:
   - a **design selector** with the four styles (`sistema`, `isometrico`, `rabisco`, `diagrama`);
   - a **"Gerar imagens"** button that starts making the slides in the chosen style. Nothing is drawn before it is
     pressed. Pressing again with another style makes a new set (each set stored under its own name).
4. **Downloads:** "Baixar carrossel (PDF)", "Baixar imagens" (ZIP) and "Copiar texto" (built).

## Contracts (versioned; a change of shape bumps `version`)

**Topic** (built): `{skill, label, total, asked, reasons[]}` from `vagas.content.topics.pick_topic`.

**Problem** (new): one real pain about the topic.
`{source: "stackoverflow"|"repo"|"job"|"profile", ref (URL or path), title, kind: "manual_work"|"repeated_code"|"misuse", score}`.
Stack Overflow: questions tagged with the topic, last 12 months, ordered by votes, with an accepted answer; the
score is the vote count. Ties break by question id, so the pick is stable.

**Tip** (new): `{problem, feature, doc_url, doc_section, before, after, why}` where `before` / `after` are short
code or step lists and `doc_url` is an official documentation page (allow-list per technology in a table).

**Script** (exists as `posts.carousel`, extended): `{version, style_hint, slides: [{kind, caption, scene_id, terms[], code?}]}`.
- `kind`: `cover | problem | why | fix | before_after | doc | question` for tips (the story kinds stay valid).
- `scene_id`: a closed vocabulary (`flow`, `repeat`, `manual`, `fix`, `code`, `doc`, `checklist`, ...), not free text;
  each style draws every `scene_id`. Free text for AI goes in an optional `scene_prompt`.
- `terms`: `[{label, term}]`, drawn as chips attached to scene objects.

**Style** (new, the person's choice): `sistema | isometrico | rabisco | diagrama` (editorial removed). A select on
the post screen; nothing is drawn until the person picks one and asks for the image.

## Deterministic path for each AI point

| Point | With AI | Without AI (always available) |
|---|---|---|
| Script (4) | Claude fills the slides from the Tip, checked by the rules; retries with the broken rule named | Templates per slide kind with slots filled from the Tip (`problem.title`, `feature`, `before`, `after`, `doc_url`), stored as rows (`carousel_templates`), so wording changes without a deploy |
| Scene (6) | The image model draws only the central scene from `scene_prompt` + the style's master prompt, then the output is quantised to the style's palette | The style's code drawing for `scene_id` |

If Claude fails or breaks a rule after `max_attempts`, the template script is used (today the draft is dropped). Text
on the image is always drawn by code (exact accents), never by the model.

## Seeds

Every random choice (jitter of hand-drawn lines, colour order, decoration placement) uses a seed derived from
`hash(post_id, slide_index, style)`. No `Math.random`, no clock, no network inside the renderers.

## Tests that guarantee the contracts

Robot (pytest, 100% coverage stays mandatory):
- topic pick: same jobs + same history -> same Topic (exists);
- Stack Overflow ranking: fixed API fixture -> same ordered Problems; ties by id; no network in tests;
- template script: a Tip fixture -> the exact expected Script JSON (golden file);
- rules: each `carousel_rules` kind passes and fails on fixtures (exists for the story kinds; extend to tip kinds);
- fallback: Claude raising / breaking rules -> the template script is stored, status `draft`.

Site (vitest, 100% coverage):
- contract: a Script fixture validates against the schema; an unknown `scene_id` or style is refused;
- every style draws every `scene_id` (table-driven test over styles x scene ids);
- determinism: rendering the same Script + style twice gives identical PNG bytes; a golden hash per style and
  fixture catches unintended visual changes (update the hash on purpose when the art changes);
- text: longest captions allowed by the rules fit (no overflow) in every style;
- AI path: the model's image is quantised to the palette and the code-drawn text is laid over it (fake gateway).

## Order of work

1. Port the four approved styles from `web/scripts/style-study/` to renderers in `web/lib/posts/styles/` (SVG +
   resvg, fonts vendored, JetBrains Mono added), with the determinism and golden tests above.
2. Style select on the post screen; image made on request.
3. Tip script: templates table, Tip and Script contracts, fallback when Claude fails.
4. Problem sources: Stack Overflow first (public API, no key needed for low volume), then jobs and profile, then
   repositories (needs read access, decision open).
