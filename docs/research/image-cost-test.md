# Image cost test (plan step 6)

Date: 2026-12-16. Script: `web/scripts/image-cost-test.ts` (`cd web && ENV_FILE=<env file> npm run image-cost-test`).

## Result: not run. The gateway refused the account

The OIDC token in `web/.env.local` had expired (12 h); a fresh one was pulled with `vercel env pull` into a scratch
file and the script ran once. The gateway was reachable and accepted the token, but every request was refused
before any image was made:

```
HTTP 403 {"error": {"message": "To use free AI Gateway credit, add a credit card in the Vercel dashboard at
https://vercel.com/gediael-s-projects/~/ai-gateway?modal=add-credit-card.", "type": "customer_verificatio..."}}
```

15 requests, 15 refusals, about 0.3 s each, no image, no charge. **There are no measured costs, latencies or
quality notes**; the numbers below are list prices only. (The script now stops at the first 401/402/403.)

## What to do to run it

1. Add a credit card to the team `gediael-s-projects` at the URL above (the free credit needs it).
2. `cd web && npx vercel env pull .env.local` (or into another file) for a fresh `VERCEL_OIDC_TOKEN`.
3. `ENV_FILE=.env.local npm run image-cost-test`: 5 topics x 3 models = 15 images at most; stops before a model
   listed over US$ 0.10 and after any image whose reported cost is over US$ 0.10. Expected total under US$ 0.20.
4. Results in `web/.image-cost-test/` (gitignored): each background, each final image with our title, and
   `results.json` with latency, the generation id and the real cost from `GET /v1/generation`.
5. Fill in the table below and choose the model; then `update image_settings set source = 'ai', model_id = '...';`.

## Candidates (list prices from the gateway's `/v1/models`, 2026-12-16)

| Model | List price / image | Size asked | Cost/image measured | Latency | Quality | Stray text? | Terms on AI markings |
|---|---|---|---|---|---|---|---|
| `bytedance/seedream-5.5` | US$ 0.02 (up to 2.6 MP) | 1440x1800, `watermark: false` | not measured | not measured | not seen | not seen | visible mark optional (`watermark` field); ByteDance/BytePlus terms on removal not found; gateway pass-through of `watermark` not verified |
| `recraft/recraft-v4.1-flash-v2` | US$ 0.007 | 1024x1280 | not measured | not measured | not seen | not seen | paid API output is yours; may not be used to train AI; no labeling clause found ([Recraft ownership](https://www.recraft.ai/docs/plans-and-billing/commercial-rights-ownership-and-copyright), [developer terms](https://www.recraft.ai/legal/developer-terms)) |
| `meta/muse-image-1.0` | US$ 0.01 | 1024x1280 | not measured | not measured | not seen | not seen | not verified |
| code drawing (no AI) | 0 | 1080x1350 | 0 | not timed (local, seconds) | seen: clean, exact accents | none (we draw it) | none |

At 30 images a month per person: Seedream US$ 0.60, Recraft US$ 0.21, Muse US$ 0.30, code US$ 0.

Refused on purpose (no "AI-generated" label is wanted): **FLUX** (Black Forest Labs terms forbid removing AI
markings) and **Grok Imagine** (xAI adds a visible "Grok" watermark and its policy forbids removing it,
[xAI watermarking](https://docs.x.ai/developers/advanced-api-usage/watermarking),
[The New Stack](https://thenewstack.io/grok-api-watermarking-default/)). Both are blocked by a check on
`image_models.id`.

Seedream's `watermark` field: [BytePlus image generation API](https://docs.byteplus.com/docs/en/modelark/image-generation-api.md);
sources disagree on its default, so the row sets it to `false` explicitly.

## What was verified without the gateway

- The code drawing and the title box render to PNG with next/og, with exact accents (ç, ã, é, õ), in 1080x1350 and
  1200x627, for the shapes and the chart styles (`web/.image-cost-test/code-*.png` when the script runs with
  `CODE_ONLY=1`).
- The whole make-once flow (claim, background, compose, upload, record, fallback on AI failure) is covered by unit
  tests with fakes (`web/tests/posts-image.test.ts`). A real gateway answer was never seen, so the response shape
  (base64 vs URL, where the generation id comes) is handled both ways but unconfirmed.
