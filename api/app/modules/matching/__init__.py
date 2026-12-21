"""Matching: job + profile -> decision (matches or not), the 0-100 score and the name of the rule that decided
(``decide``). The eliminatory rules are a named pipeline (``RULE_LABELS`` names them for the screen); no LLM
in the decision. ``job_terms`` (the job's skill terms and which of them the profile has) also feeds the
resume."""

from .decision import (
    DEFAULT_THRESHOLD,
    RULE_LABELS,
    JobTerms,
    MatchDecision,
    MatchSettings,
    decide,
    job_terms,
)
from .eligibility import AffirmativeGroup, EligibilityRules

__all__ = [
    "DEFAULT_THRESHOLD",
    "RULE_LABELS",
    "AffirmativeGroup",
    "EligibilityRules",
    "JobTerms",
    "MatchDecision",
    "MatchSettings",
    "decide",
    "job_terms",
]
