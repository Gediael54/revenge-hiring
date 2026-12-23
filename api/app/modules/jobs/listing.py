"""The job list's labels: what each collected job shows and is filtered by on the site (level, work mode,
contract, salary band, benefits, company, platform), read by rules from the tables job_label_rules,
salary_bands and job_list_settings (supabase/migrations/20261221150000_job_list_rules.sql).

Every pattern runs on the plain text of its field (lowercase, accents removed) with ASCII word boundaries, as
the site's lists did (web/lib/jobFields.ts, beneficios.ts and vagas.ts, deleted when the site moved to the
API)."""

from __future__ import annotations

import math
import re
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

Row = Mapping[str, Any]

LISTING_TABLES = ("job_label_rules", "salary_bands", "job_list_settings")
FACETS = ("level", "work_mode", "contract", "benefit", "platform")

_COMBINING = re.compile("[\u0300-\u036f]")
# an amount: "12.000", "12 000", "12000", optionally with cents and "mil"/"k"
# (Unicode \s, as in JavaScript: the no-break space of "R$ 9.000"; ASCII word boundary after "mil"/"k")
_AMOUNT = re.compile(
    r"([0-9]{1,3}(?:[.\s][0-9]{3})+|[0-9]+)(?:,[0-9]{1,2})?\s*(mil(?![A-Za-z0-9_])|k(?![A-Za-z0-9_]))?"
)
_NOTE = re.compile(r"\s*\(.*\)\s*\Z")  # "." stops at a line break, as in JavaScript
THOUSAND = 1000
MONTHS = 12


def plain(text: str | None) -> str:
    """Lowercase with the accents removed (the site's ``normalize("NFD")`` without U+0300-U+036F)."""
    return _COMBINING.sub("", unicodedata.normalize("NFD", text or "")).lower()


@dataclass(frozen=True)
class Label:
    label: str
    pattern: re.Pattern[str]
    key: str | None = None


@dataclass(frozen=True)
class SalaryBand:
    label: str
    max_monthly: float | None  # None: no ceiling


@dataclass(frozen=True)
class ListingRules:
    labels: Mapping[str, Sequence[Label]]  # facet -> labels in table order
    salary_bands: Sequence[SalaryBand]
    settings: Mapping[str, str]

    @classmethod
    def from_rows(cls, tables: Mapping[str, Sequence[Row]]) -> ListingRules:
        """From the rows of LISTING_TABLES ({table: rows}, as PostgREST returns them)."""
        labels: dict[str, list[Label]] = {facet: [] for facet in FACETS}
        for r in sorted(tables["job_label_rules"], key=lambda r: (r["facet"], r["position"])):
            labels[r["facet"]].append(Label(r["label"], re.compile(r["pattern"], re.ASCII), r.get("key")))
        bands = [
            SalaryBand(b["label"], None if b.get("max_monthly") is None else float(b["max_monthly"]))
            for b in sorted(tables["salary_bands"], key=lambda b: b["position"])
        ]
        settings = {s["key"]: s["value"] for s in tables["job_list_settings"]}
        return cls(labels, bands, settings)

    def _first(self, facet: str, text: str) -> str | None:
        return next((x.label for x in self.labels[facet] if x.pattern.search(text)), None)

    def _all(self, facet: str, text: str) -> list[str]:
        return [x.label for x in self.labels[facet] if x.pattern.search(text)]

    @property
    def not_informed(self) -> str:
        return self.settings["not_informed_label"]

    def _list(self, key: str) -> list[str]:
        return [x.strip() for x in self.settings[key].split(",")]

    @property
    def inactive_statuses(self) -> list[str]:
        """Statuses that ask for nothing more: hidden until the person picks one of them."""
        return self._list("inactive_statuses")

    @property
    def published_days(self) -> list[int]:
        """The windows of the "published" filter, in days."""
        return [int(d) for d in self._list("published_days")]

    @property
    def jobs_per_page(self) -> int:
        return int(self.settings["jobs_per_page"])

    # ------------------------------------------------------------------ labels of one job
    def levels(self, seniority: str | None) -> list[str]:
        """Every level the job states ("Sênior (Tech Lead)": Sênior and Liderança); none: not informed."""
        return self._all("level", plain(seniority)) or [self.not_informed]

    def work_mode(self, raw: str | None) -> str:
        """The first work mode named (hybrid comes first: "Remoto ou híbrido" asks for the office)."""
        return self._first("work_mode", plain(raw)) or self.not_informed

    def contracts(self, raw: str | None) -> list[str]:
        """Every contract type the job offers ("CLT ou PJ" is both); a text naming none of them is "Outro"."""
        text = plain(raw).strip()
        if not text or re.search(self.settings["contract_not_informed_pattern"], text, re.ASCII):
            return [self.not_informed]
        return self._all("contract", text) or [self.settings["contract_other_label"]]

    def monthly_salary(self, raw: str | None) -> int | None:
        """Highest monthly amount written ("R$ 9.000 a R$ 12.000" -> 12000; "8k" -> 8000); yearly / 12."""
        text = plain(raw)
        least = float(self.settings["min_salary_value"])
        values = []
        for m in _AMOUNT.finditer(text):
            n = int(re.sub(r"[.\s]", "", m.group(1))) * (THOUSAND if m.group(2) else 1)
            if n >= least:
                values.append(n)
        if not values:
            return None
        top = max(values)
        yearly = re.search(self.settings["yearly_salary_pattern"], text, re.ASCII)
        return math.floor(top / MONTHS + 0.5) if yearly else top

    def salary_band(self, raw: str | None) -> str:
        """The band of the highest monthly amount; no amount: not informed."""
        n = self.monthly_salary(raw)
        if n is None:
            return self.not_informed
        return next(b.label for b in self.salary_bands if b.max_monthly is None or n <= b.max_monthly)

    def benefits(self, benefits: str | None, health_plan: str | None) -> list[str]:
        """The keys of the benefits the job offers, in table order (health also from plano_saude = "Sim")."""
        text = plain(benefits).strip()
        stated = bool(text) and not re.search(self.settings["benefits_not_informed_pattern"], text, re.ASCII)
        health = self.settings["health_benefit_key"]
        return [
            str(b.key)
            for b in self.labels["benefit"]
            if (b.key == health and health_plan == "Sim") or (stated and b.pattern.search(text))
        ]

    def company(self, name: str | None) -> str:
        return (name or "").strip() or self.settings["unknown_company_label"]

    def platform(self, origin: str | None) -> str:
        """Hiring platform: "Gupy (Itaú Unibanco)" -> "Gupy"; a company's own site or portal as one."""
        bare = _NOTE.sub("", origin or "", count=1).strip()
        if not bare:
            return self.settings["unknown_platform_label"]
        return self._first("platform", plain(bare)) or bare

    def benefit_labels(self) -> list[dict[str, str]]:
        """The benefit filter's options: key and label, in table order."""
        return [{"key": str(b.key), "label": b.label} for b in self.labels["benefit"]]

    def options(self) -> dict[str, list[str]]:
        """Each filter's fixed options, in table order, "not informed" (and "Outro" for contracts) last."""
        ni = self.not_informed

        def labels(facet: str) -> list[str]:
            return [x.label for x in self.labels[facet]]

        return {
            "level": [*labels("level"), ni],
            "work_mode": [*labels("work_mode"), ni],
            "salary_band": [*(b.label for b in self.salary_bands), ni],
            "contract": [*labels("contract"), self.settings["contract_other_label"], ni],
        }
