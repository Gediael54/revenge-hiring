"""Daily job: one LinkedIn post draft per active profile.

    python -m vagas.content          # needs SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY and Claude (see llm.py)

Does nothing while post_settings.daily_drafts_enabled is false (the default). On the weekdays listed in
post_settings.carousel_weekdays (none by default) the draft is a carousel: Claude also writes the slides' script. A profile that already has today's
post, has too few recent matching jobs, or has no fitting topic is skipped. The image is made later by the site.
"""
from __future__ import annotations

import logging
from datetime import date, timedelta
from typing import Callable

from .. import llm
from . import carousel
from . import rules as post_rules
from .drafts import write_draft
from .topics import pick_topic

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


def run(banco, today: date | None = None, call: Callable[..., dict] = llm.claude_json) -> int:
    """Creates today's drafts; returns how many were stored."""
    today = today or date.today()
    settings = banco.post_settings()
    if not settings["daily_drafts_enabled"]:
        log.info("posts: daily drafts are off (post_settings.daily_drafts_enabled)")
        return 0
    window, no_repeat = int(settings["jobs_window_days"]), int(settings["no_repeat_days"])
    rules = post_rules.load(banco.post_rules())
    # carousel days (post_settings.carousel_weekdays): Claude also writes the slides, checked by carousel_rules
    slides = carousel.load(banco.carousel_rules()) if carousel.is_carousel_day(settings, today) else None
    created = 0
    for profile in banco.perfis_ativos():
        pid, name = profile["id"], profile["nome"]
        if banco.has_post(pid, today):
            log.info("[%s] posts: today's draft already exists", name)
            continue
        jobs = banco.recent_matching_jobs(pid, today - timedelta(days=window))
        topic = pick_topic(jobs, banco.recent_topics(pid, today - timedelta(days=no_repeat)),
                           profile.get("perfil_estruturado"))
        if topic is None or topic.total < int(settings["min_jobs"]):
            log.info("[%s] posts: no topic today (%d recent matching jobs)", name, len(jobs))
            continue
        try:
            draft = write_draft(profile.get("perfil") or "", topic, rules, int(settings["max_attempts"]), call, slides)
        except llm.ErroLLM as error:
            log.warning("[%s] posts: Claude failed writing the draft: %s", name, error)
            continue
        banco.insert_post(post_row(pid, today, topic, draft, window, no_repeat))
        created += 1
        log.info("[%s] posts: %s draft about %s (%s)", name, draft.format, topic.label,
                 "ok" if draft.passed else "rules failed")
    return created


def main() -> int:
    from ..banco import Banco

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    log.info("posts: %d drafts created", run(Banco()))
    return 0
