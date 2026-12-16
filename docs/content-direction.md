# Content direction for posts and carousels (decided 2026-12-16)

Decisions from the session of 2026-12-16. They change what the posts engine writes and how the image is made; the
engine is rebuilt on top of them after the image prototypes are approved (prototype first, then the model).

## What a post is

- **Specific professional tips, not introductions.** Not "Airflow is the conductor of the data orchestra" but a tip
  a senior would give: a feature, a setting, a practice, with the reason.
- **Main theme: mistakes from doing by hand what a tool already does, and needless repeated code.** The tip shows
  the manual or repeated way and the tool feature / good practice that removes it ("you do X by hand; Y already does
  it").
- **Source of truth: the technology's official documentation.** Each tip points to the doc page it comes from; the
  documentation is what makes the tip correct and checkable, not the model's memory.
- **The image is the whole presentation.** The carousel explains everything on its own; the post text is short (a
  hook line and hashtags), no long supporting text.

## Where the problems come from (all four)

1. **Stack Overflow:** questions about the topic's technology from the last 12 months, ordered by votes, with an
   accepted answer (the current, real pain).
2. **The person's repositories:** repeated code or manual steps found in their own code (needs access to the
   repositories).
3. **The jobs:** repetitive tasks described in the collected jobs ("manter relatórios manuais", ...).
4. **The profile / interview:** what the person says they do by hand at work.

## Focus per profile (data, not code)

Each profile has its own content focus. Example: the owner's profile (Gediael) is tips in the style of deep,
"under the hood" technical content: low level, AI, and some programming. Stored with the profile, not hardcoded.

## Image style: the person picks it

- No image is generated automatically. On the post screen there is a select with the styles, and the image is made
  when the person chooses and asks for it.
- Options: **sistema**, **isométrico**, **rabisco à mão**, **diagrama** (see the prototype board "Estilos de
  arte"). **Editorial was removed.**

## Still open

- How repository access is granted (which repositories, read-only token) for source 2.
- Video stays documented only (`docs/video.md`).
