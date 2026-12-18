"""Jobs: the job as the engines read it (``JobPosting``) and its fields read without an LLM
(``extract_fields``): work mode, seniority, salary, contract, benefits, activities, requirements, language,
track, deadline, and the skills it asks for (``job_skills``). Listing, search and filters come in step 9
(docs/plan.md)."""

from .fields import (
    HYBRID,
    LEVELS,
    NOT_INFORMED,
    ONSITE,
    REMOTE,
    ExtractedJob,
    JobContract,
    Salary,
    extract_fields,
    job_skills,
    language,
    split_sections,
)
from .posting import JobPosting, work_mode_of

__all__ = [
    "HYBRID",
    "LEVELS",
    "NOT_INFORMED",
    "ONSITE",
    "REMOTE",
    "ExtractedJob",
    "JobContract",
    "JobPosting",
    "Salary",
    "extract_fields",
    "job_skills",
    "language",
    "split_sections",
    "work_mode_of",
]
