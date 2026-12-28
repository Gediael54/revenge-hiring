"""Content module: the daily LinkedIn post drafts (plan step 6, docs/posts.md).

    topics.pick_topic   deterministic topic: demand in the profile's recent jobs x what the profile has done
    (app.modules.content.rules: LinkedIn best practices, table post_rules, checked on every draft)
    drafts.write_draft  the text, by Claude in the person's voice, retried while a rule fails
    carousel.check      the slides' script of a carousel draft (table carousel_rules)
    contracts           Problem, Tip and Script (the tip carousel stored in posts.carousel), the scene vocabulary
    problems            Stack Overflow, jobs, profile (and repositories, off) -> Problems
    tips                official-doc allow-list, the tip catalogue, the tip for a topic (Claude proposal optional)
    script              Tip -> Script from the templates (Claude optional, template fallback) and the post's hook
    coherence           the whole tip carousel makes sense (table tip_rules)
    job.run             one draft per active profile per day (python -m vagas.content), off until post_settings says on

The image (or the carousel's slides and PDF) is made by the site the first time the post is opened (web/lib/posts), not here.
"""
