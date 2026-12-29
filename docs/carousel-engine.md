# Carousel engine: contracts, deterministic path and tests (spec, 2026-12-16)

Goal: the engine works **without any AI**. AI is an optional helper at two points (writing the script, illustrating
the scene); every stage has a deterministic path that alone produces a publishable carousel, and the same input
always gives the same output, byte for byte. Content decisions are in `docs/content-direction.md`; the approved
image styles are the prototype board "Estilos de arte" and the study code in `web/scripts/style-study/`.

## Pipeline

```
1 topic        jobs + profile focus            -> Topic            (built, deterministic)
2 problems     Stack Overflow / repos / jobs / profile -> Problem[] (built, robot; repos: stub)
3 solution     official documentation pages    -> Tip              (built, robot: catalogue)
4 script       Tip                             -> Script           (built, robot: template; Claude optional)
5 checks       Script + rules tables           -> RuleResult[]     (built: story and tip scripts)
6 render       Script + Style (picked by the person) -> Slide PNG[] + PDF (styles to port)
7 recheck      each slide + its layout         -> CheckResult[]    (to build; redo or fall back on failure)
8 store        PNGs + PDF                      -> post-images bucket, immutable names (built)
```

## The flow the person sees (decided 2026-12-16)

1. **Analyse the content:** the engine picks the topic and finds the problems and the documented fix (stages 1-3).
2. **Generate the story:** the script of the slides (stage 4), shown as text on the post screen.
3. **Images from the story:** on the post screen there are two controls:
   - a **design selector** with the four styles (`sistema`, `isometrico`, `rabisco`, `diagrama`);
   - a **"Gerar imagens"** button that starts making the slides in the chosen style. Nothing is drawn before it is
     pressed. Pressing again with another style makes a new set (each set stored under its own name).
4. **Re-check of every image** (automatic, before anything is offered for download), see "Image re-check" below;
   the person can also ask to redo one slide ("Refazer este quadro").
5. **Publication title:** a title for the post, made with the script (template or Claude, checked by rules: length,
   names the feature) and **editable by the person** on the screen. It is the title LinkedIn asks for a document
   post, the PDF's title metadata and the download file name (`<titulo>.pdf`).
6. **Downloads:** "Baixar carrossel (PDF)", "Baixar imagens" (ZIP) and "Copiar texto" (built).

## Image re-check (stage 7)

Every slide is checked after it is drawn; downloads appear only when all slides pass. The renderer returns, with the
PNG, the layout it used (boxes of the title, captions, chips and the scene's key element), so most checks are exact
geometry, not image guessing. Limits are rows in a table (`image_checks`), like the text rules.

| Check | How (deterministic) | On failure |
|---|---|---|
| Size | PNG is 1080x1350; PDF pages match; PDF under the LinkedIn limit | redo |
| Text fits | every text box inside the 60 px safe margin; no line wider than its box; the font shrink floor not passed | shorter template wording, then redo |
| No overlap | text boxes and chips do not intersect the scene's key element or each other | move to the layout's alternate slot, redo |
| Legibility | contrast of each text colour against the pixels under its box (WCAG ratio >= 4.5 body, >= 3 large) | switch to the style's dark/light variant, redo |
| Accents | the text drawn is exactly the script's text (rendered from our strings with embedded fonts; checked by comparing the layout's strings) | redo |
| Palette (AI scene) | share of pixels within the style's palette after quantisation above the limit | redo with AI up to N times, then the code drawing |
| No text in AI scene | the scene area has no text-like blobs (optional OCR check, off by default) | redo with AI, then the code drawing |
| Consistency | all slides of a set have the same style id and palette version | redo the odd slide |

**The whole carousel must make sense** (story checks, on the script, before and after drawing):

| Check | How (deterministic) |
|---|---|
| Arc | kinds in the allowed order: cover first, problem before fix, fix before doc, question last |
| One subject | the feature named on the fix slide is the one in the cover title and on the doc slide; the doc URL belongs to the topic's technology (allow-list) |
| Terms | every term shown on a chip is introduced on or before the slide that uses it; no chip without its term |
| Before / after | `before` and `after` are both present, differ, and the `after` uses the feature named |
| No repeats | no two captions say the same thing (normalised text similarity under a limit) |
| Images follow the story | each slide's drawn `scene_id` is the one its kind allows; the set has the length of the script |

A failure sends the script back (Claude with the rule named, or the template), never to the person.

Order of fallbacks: AI scene -> AI again (up to `max_ai_attempts`) -> code drawing of the same `scene_id`. A code
drawing that fails a check is a bug (the tests below must catch it before deploy), so it is logged and the set is
not offered.

## Contracts (versioned; a change of shape bumps `version`)

**Topic** (built): `{skill, label, total, asked, reasons[]}` from `app.modules.content.drafting.topics.pick_topic`.

**Problem** (new): one real pain about the topic.
`{source: "stackoverflow"|"repo"|"job"|"profile", ref (URL or path), title, kind: "manual_work"|"repeated_code"|"misuse", score}`.
Stack Overflow: questions tagged with the topic, last 12 months, ordered by votes, with an accepted answer; the
score is the vote count. Ties break by question id, so the pick is stable.

**Tip** (new): `{problem, feature, doc_url, doc_section, before, after, why}` where `before` / `after` are short
code or step lists and `doc_url` is an official documentation page (allow-list per technology in a table).

**Script** (exists as `posts.carousel`, extended): `{version, publication_title, style_hint, slides: [{kind, caption, scene_id, terms[], code?}]}`.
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
- re-check: each check passes and fails on fixture layouts; a failing AI scene goes through retries to the code
  drawing; every code drawing of every style and `scene_id` passes all checks with the longest captions;
- AI path: the model's image is quantised to the palette and the code-drawn text is laid over it (fake gateway).

## Status of the robot side (branch `feature/tip-script`, 2026-12-16)

Built in `api/app/modules/content/drafting/` with migration `20261216210000_tip_script.sql`; tests in `api/tests/test_content_tips.py`
(100% coverage, no network, no Claude).

| Piece | Code | Data (tables) |
|---|---|---|
| Contracts: Problem, Tip, Script, `SCENE_IDS`, `SCRIPT_SCHEMA` | `contracts.py` | schema copy: `api/tests/fixtures/tip_script/script.schema.json` |
| Stack Overflow source | `problems.StackOverflow` | `doc_sources.stackoverflow_tag`, `post_settings.stackoverflow_*` |
| Jobs and profile sources | `problems.job_problems`, `problems.profile_problems` | `problem_phrases` |
| Repositories | `problems.RepoSource` (stub, logs only) | `post_settings.repo_problems_enabled` (off) |
| Content focus | `problems.Focus`, `topics.pick_topic(focus=...)`, `tips.select_tip` | `content_focus`, `profiles.content_focus_id` |
| Tip (deterministic) | `tips.load_tips`, `tips.select_tip` | `tips` (11 seed tips), `doc_sources` (allow-list) |
| Tip (Claude, optional) | `tips.propose_tip` (not wired into the job yet) | allow-list checked before Claude is called |
| Script (template / Claude) | `script.template_script`, `script.write_script` | `carousel_templates`, `post_settings.tip_script_claude` (off) |
| Story coherence | `coherence.check` | `tip_rules` |
| Daily job | `job.TipContext` | `post_settings.carousel_script` (`tip` by default), `posts.tip_id` |

**Script as stored in `posts.carousel`** (version 1), exactly the contract above plus two optional fields:
- `tip` (top level, optional): `{id, technology, feature, feature_code, doc_url, doc_section, problem_ref}`. Filled by
  the robot from the Tip, never by Claude. The coherence checks use it ("one subject", "doc in the allow-list",
  "after uses the feature"); the site may show the documentation link from it.
- `scene_prompt` (per slide, optional): only on the Claude path for AI scenes; the templates never set it.
- `code` is present only on `before_after` slides; `terms` is always a list (empty on most slides).

**Scene vocabulary** (`contracts.SCENE_IDS`): `cover`, `manual`, `repeat`, `flow`, `fix`, `checklist`, `code`, `doc`,
`question`. Allowed per kind (row `tip_rules.scenes`): cover `cover`; problem `manual|repeat`; why `flow|repeat`; fix
`fix|checklist`; before_after `code`; doc `doc`; question `question`.

**Tip carousel day** (`post_settings.carousel_weekdays` lists the day and `carousel_script = 'tip'`): topic (focus
first) -> tips of the topic's technology -> Problems from Stack Overflow (`/2.3/search/advanced`, `tagged`,
`accepted=True`, `fromdate` = 365 days ago, `sort=votes`; ties by question id; `backoff` respected; error 502 stops
the source for the run; `STACKEXCHANGE_KEY` optional) + jobs + profile -> tip: not used by the profile before, matched
by a Problem, more focus terms, stronger Problem, id -> template script (or Claude, checked by `tip_rules`, with the
template when Claude fails or still breaks a rule after `max_attempts`) -> body = hook line + hashtags, checked by
the `post_rules` whose `applies_to` has `tip`. Status `draft` when every rule passes. A topic without a tip in the
catalogue gets the story carousel (Claude) as before.

Golden fixtures shared with the site: `api/tests/fixtures/tip_script/script-python-tenacity.json` and
`script-airflow-pools.json` (from `tip-*.json`), recorded Stack Overflow answers `stackoverflow-*.json`, and the seed
rows in `api/tests/fixtures/tip_script/seed/` (dumped from a local Postgres after all migrations).

## Order of work

1. Port the four approved styles from `web/scripts/style-study/` to renderers in `web/lib/posts/styles/` (SVG +
   resvg, fonts vendored, JetBrains Mono added), with the determinism and golden tests above.
2. Style select on the post screen; image made on request.
3. Tip script: templates table, Tip and Script contracts, fallback when Claude fails. **Robot side built** (above).
4. Problem sources: Stack Overflow first (public API, no key needed for low volume), then jobs and profile, then
   repositories (needs read access, decision open). **Built** except repositories (interface and a disabled stub).
