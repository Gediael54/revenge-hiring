"""Content module: the daily LinkedIn post drafts (plan step 6, docs/posts.md).

    topics.pick_topic   deterministic topic: demand in the profile's recent jobs x what the profile has done
    rules.check         LinkedIn best practices (table post_rules) checked on every draft
    drafts.write_draft  the text, by Claude in the person's voice, retried while a rule fails
    carousel.check      the slides' script of a carousel draft (table carousel_rules)
    job.run             one draft per active profile per day (python -m vagas.content), off until post_settings says on

The image (or the carousel's slides and PDF) is made by the site the first time the post is opened (web/lib/posts), not here.
"""
