# Video from the carousel script (documented, not planned)

**Status (decided 2026-12-16): no video for now.** The carousel is the format. This page keeps the idea so it can be
picked up later without redoing the design. Nothing here is built.

## One script, several outputs

```
topic of the day ──> SCRIPT (Claude) ──> scenes
                       │  per scene: drawing, short caption, terms, narration, motion
                       ├──> CAROUSEL: image + caption per slide → PDF (LinkedIn)    ← built
                       └──> VIDEO: same images + voice + motion + subtitles → MP4  ← later, if ever
                                   (YouTube Shorts, Reels, LinkedIn video)
```

The script is the source of truth; carousel and video are two renderers of it. Fields a video would need on top of
today's carousel script, per scene:
- `narration`: 1-2 spoken sentences, looser than the written caption (speech is not reading);
- `motion`: what moves in the scene (e.g. "the blocks ride the conveyor from 1 to 4").

They are not added to the script yet (no video now), so the Claude schema and `carousel_rules` stay as they are.

## How the video would be made

- **Format:** vertical 9:16 (1080x1920), 45-90 s; one cut serves Shorts, Reels and LinkedIn. Scenes would be drawn
  with a safe area that fits both 4:5 (carousel) and 9:16.
- **Timing:** each scene lasts as long as its narration; elements enter with simple animation; burnt-in subtitles,
  since most people watch muted.
- **Where:** rendered by code in GitHub Actions (where the robot already runs), with Remotion (React, like the site)
  or ffmpeg. Not on Vercel functions: video rendering is heavy.
- **Voice (open decision):**
  - the person's own recorded voice: the engine writes the narration, the person records scene by scene on the phone
    and the system assembles it; authentic and free, but one recording per day at a daily cadence;
  - synthetic voice: fully automatic, per-minute cost (not researched yet);
  - cloned voice: automatic with the person's voice; needs a sample and the provider's terms.

## YouTube channel (idea)

Start with Shorts from the same daily videos; long videos (5-10 min per technology) need deeper scripts and are a
separate phase, only if Shorts work.
