"""The daily LinkedIn post drafts (docs/posts.md). Only the robot runs them: Stack Overflow is read with the
``collection`` extra, and Claude with its command line.

- topics: the deterministic topic, demand in the profile's recent jobs x what the profile has done.
- drafts: the text, by Claude in the person's voice, retried while a rule (table post_rules) fails.
- carousel: the check of a story carousel's slides (table carousel_rules).
- contracts: Problem, Tip and Script (the tip carousel stored in posts.carousel) and the scene vocabulary.
- problems: Stack Overflow, jobs, profile (and repositories, off) -> Problems.
- tips: the allow-list of official docs, the catalogue and the tip for a topic (Claude's proposal is
optional).
- script: Tip -> Script from the templates (Claude optional, the template as fallback) and the post's hook.
- coherence: the whole tip carousel makes sense (table tip_rules).
- job: ``run``, one draft per active profile a day, off until post_settings says on.

The image (or the carousel's slides and PDF) is made by the site when the post is opened (web/lib/posts)."""
