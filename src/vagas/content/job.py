"""Daily job: one LinkedIn post draft per active profile.

    python -m vagas.content          # needs SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY and Claude (see app/shared/claude.py)

Does nothing while post_settings.daily_drafts_enabled is false (the default). On the weekdays listed in
post_settings.carousel_weekdays (none by default) the draft is a carousel:
  - carousel_script = 'tip' (default): a tip carousel (docs/carousel-engine.md). Problems from Stack Overflow, the
    jobs and the profile; the tip from the catalogue; the script from the templates (or Claude when
    tip_script_claude is on, with the template as fallback). No AI is needed. When the topic has no tip in the
    catalogue, the story carousel below is made instead.
  - carousel_script = 'story': Claude writes a metaphor story with the text.
A profile that already has today's post, has too few recent matching jobs, or has no fitting topic is skipped. The
image is made later by the site.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Callable

from app.modules.content import rules as post_rules

from app.modules.enrichment import profile_label
from app.shared import claude
from . import carousel, coherence, problems, script, tips
from .drafts import write_draft
from .topics import Topic, pick_topic

log = logging.getLogger(__name__)


def post_row(profile_id: str, today: date, topic, draft, window_days: int, no_repeat_days: int) -> dict:
    return {
        "perfil_id": profile_id,
        "created_on": today.isoformat(),
        "topic_key": topic.key,
        "topic_label": topic.label,
        "reasons": topic.reasons(window_days, no_repeat_days),
        "stats": topic.stats,
        "title": draft.title,
        "subtitle": topic.subtitle,
        "body": draft.body,
        "rule_results": [r.as_row() for r in draft.results],
        "status": "draft" if draft.passed else "rejected",
        "format": draft.format,
        "carousel": draft.carousel,
    }


@dataclass
class TipContext:
    """Everything a tip carousel needs, read once per run."""
    sources: tips.DocSources
    catalogue: list[tips.CatalogueTip]
    templates: script.Templates
    rules: list[coherence.TipRule]
    text_rules: list[post_rules.PostRule]
    phrases: list[problems.PhraseRule]
    stackoverflow: problems.StackOverflow | None
    repos: problems.RepoSource
    claude: Callable[..., dict] | None
    max_attempts: int

    @staticmethod
    def load(banco, settings: dict, call: Callable[..., dict],
             stackoverflow: problems.StackOverflow | None) -> "TipContext":
        sources = tips.DocSources(banco.doc_sources())
        phrases = problems.load_phrases(banco.problem_phrases())
        if settings.get("stackoverflow_enabled", True):
            stackoverflow = stackoverflow or problems.StackOverflow(
                page_size=int(settings.get("stackoverflow_page_size", 30)),
                window_days=int(settings.get("stackoverflow_window_days", 365)), phrases=phrases)
        else:
            stackoverflow = None
        return TipContext(
            sources=sources, catalogue=tips.load_tips(banco.tips(), sources),
            templates=script.load_templates(banco.carousel_templates()), rules=coherence.load(banco.tip_rules()),
            text_rules=post_rules.load(banco.post_rules(), "tip"), phrases=phrases,
            stackoverflow=stackoverflow, repos=problems.RepoSource(bool(settings.get("repo_problems_enabled"))),
            claude=call if settings.get("tip_script_claude") else None, max_attempts=int(settings["max_attempts"]))

    def find_tip(self, topic: Topic, jobs: list[dict], structured: dict | None, used: set[str],
                 focus: problems.Focus, today: date) -> tips.Tip | None:
        found = tips.candidates(topic.key, self.catalogue)
        if not found:
            return None
        source = self.sources.get(topic.key) or self.sources.get(found[0].tip.technology)
        tag = source.stackoverflow_tag if source else ""
        pool: list = []
        if self.stackoverflow is not None and tag:
            pool += self.stackoverflow.problems(tag, today)
        pool += problems.job_problems(jobs, self.phrases)
        pool += problems.profile_problems(structured, self.phrases)
        pool += self.repos.problems(tag, today)
        return tips.select_tip(topic.key, pool, self.catalogue, used, focus)

    def post(self, profile_id: str, today: date, topic: Topic, tip: tips.Tip, window: int, no_repeat: int) -> dict:
        draft = script.write_script(tip, self.templates, self.rules, self.sources, self.max_attempts, self.claude)
        body = script.post_body(tip, self.templates)
        results = post_rules.check(body, topic.label, self.text_rules) + draft.results
        return {
            "perfil_id": profile_id,
            "created_on": today.isoformat(),
            "topic_key": topic.key,
            "topic_label": topic.label,
            "reasons": topic.reasons(window, no_repeat),
            "stats": topic.stats,
            "title": draft.script["publication_title"],
            "subtitle": topic.subtitle,
            "body": body,
            "rule_results": [r.as_row() for r in results],
            # Claude failing or breaking a rule falls back to the template: the draft is still stored as a draft
            "status": "draft" if all(r.passed for r in results) else "rejected",
            "format": "carousel",
            "carousel": draft.script,
            "tip_id": tip.id,
        }


def run(banco, today: date | None = None, call: Callable[..., dict] = claude.claude_json,
        stackoverflow: problems.StackOverflow | None = None) -> int:
    """Creates today's drafts; returns how many were stored."""
    today = today or date.today()
    settings = banco.post_settings()
    if not settings["daily_drafts_enabled"]:
        log.info("posts: daily drafts are off (post_settings.daily_drafts_enabled)")
        return 0
    window, no_repeat = int(settings["jobs_window_days"]), int(settings["no_repeat_days"])
    rows = banco.post_rules()
    carousel_day = carousel.is_carousel_day(settings, today)
    # carousel days (post_settings.carousel_weekdays): a tip carousel, or Claude's story checked by carousel_rules
    slides = carousel.load(banco.carousel_rules()) if carousel_day else None
    rules = post_rules.load(rows, "story" if carousel_day else "single")
    tip_ctx = (TipContext.load(banco, settings, call, stackoverflow)
               if carousel_day and settings.get("carousel_script", "story") == "tip" else None)
    # the profile's content focus (perfis.content_focus_id -> content_focus) ranks topics and tips
    focuses = {r["id"]: problems.load_focus(r) for r in banco.content_focus()}
    created = 0
    for profile in banco.perfis_ativos():
        pid, name = profile["id"], profile_label(profile["id"])
        if banco.has_post(pid, today):
            log.info("[%s] posts: today's draft already exists", name)
            continue
        jobs = banco.recent_matching_jobs(pid, today - timedelta(days=window))
        focus = focuses.get(profile.get("content_focus_id") or "", problems.NO_FOCUS)
        topic = pick_topic(jobs, banco.recent_topics(pid, today - timedelta(days=no_repeat)),
                           profile.get("perfil_estruturado"), focus.terms)
        if topic is None or topic.total < int(settings["min_jobs"]):
            log.info("[%s] posts: no topic today (%d recent matching jobs)", name, len(jobs))
            continue
        if tip_ctx is not None:
            tip = tip_ctx.find_tip(topic, jobs, profile.get("perfil_estruturado"), banco.used_tips(pid), focus, today)
            if tip is not None:
                row = tip_ctx.post(pid, today, topic, tip, window, no_repeat)
                banco.insert_post(row)
                created += 1
                log.info("[%s] posts: tip carousel %s about %s (%s)", name, tip.id, topic.label, row["status"])
                continue
            log.info("[%s] posts: no tip for %s in the catalogue; story carousel instead", name, topic.label)
        try:
            draft = write_draft(profile.get("perfil") or "", topic, rules, int(settings["max_attempts"]), call, slides)
        except claude.ClaudeError as error:
            log.warning("[%s] posts: Claude failed writing the draft: %s", name, error)
            continue
        banco.insert_post(post_row(pid, today, topic, draft, window, no_repeat))
        created += 1
        log.info("[%s] posts: %s draft about %s (%s)", name, draft.format, topic.label,
                 "ok" if draft.passed else "rules failed")
    return created


def main() -> int:
    from ..banco import Banco
    from app.modules.enrichment.engines import use_catalog

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    banco = Banco()
    use_catalog(banco)  # the topics and tips match technologies with the catalog's vocabulary
    log.info("posts: %d drafts created", run(banco))
    return 0
