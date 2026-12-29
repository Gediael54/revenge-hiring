"""The sites the robot covers, from its config, as the "Sites de carreira" screen shows them."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

PAGE = "Página (Claude)"

# readable names for the tokens that do not explain themselves
NAMES = {
    "abinbev": "AB InBev",
    "btgpactual": "BTG Pactual",
    "xpinc": "XP Inc.",
    "inter": "Banco Inter",
    "c6bank": "C6 Bank",
    "quintoandar": "QuintoAndar",
    "ebanx": "EBANX",
    "rdstation": "RD Station",
    "bancopan": "Banco PAN",
    "ifoodcarreiras": "iFood",
    "wildlifestudios": "Wildlife Studios",
    "gympass": "Wellhub (Gympass)",
    "knowbe4": "KnowBe4",
    "vtex": "VTEX",
    "ciandt": "CI&T",
    "bv": "banco BV",
    "a3data": "A3Data",
    "BoschGroup": "Bosch",
    "vemproitau": "Itaú",
    "pagseguro": "PagBank",
    "genteraizen": "Raízen",
    "hapvidandi": "Hapvida",
    "rededor": "Rede D'Or",
    "dasacorp": "Dasa",
    "magazineluiza": "Magazine Luiza",
    "contaazul": "Conta Azul",
    "remessaonline": "Remessa Online",
    "grupoboticario": "Grupo Boticário",
    "dtidigital": "dti digital",
    "vr": "VR",
    "nava": "NAVA",
    "kpmg": "KPMG",
    "devsavant": "DevSavant",
    "latamcent": "LatamCent",
    "searchapi": "SearchApi",
}


def _name(token: str) -> str:
    return NAMES.get(token, token[:1].upper() + token[1:])


# the systems whose config is a list of company tokens, and the address of a token's page
BY_TOKEN = (
    ("greenhouse", "Greenhouse", "https://job-boards.greenhouse.io/{}"),
    ("lever", "Lever", "https://jobs.lever.co/{}"),
    ("ashby", "Ashby", "https://jobs.ashbyhq.com/{}"),
    ("smartrecruiters", "SmartRecruiters", "https://jobs.smartrecruiters.com/{}"),
    ("inhire", "InHire", "https://{}.inhire.app/vagas"),
    ("workable", "Workable", "https://apply.workable.com/{}/"),
    ("recruitee", "Recruitee", "https://{}.recruitee.com/"),
)
# the portals that are only turned on or off
PORTALS = (
    ("amazon", "Amazon", "https://www.amazon.jobs/en/search?country=BRA"),
    ("capgemini", "Capgemini", "https://careers.capgemini.com/"),
    ("ibm", "IBM", "https://www.ibm.com/br-pt/careers"),
)


def base_sites(cfg: Mapping[str, Any]) -> list[dict[str, str]]:
    """One row per company or page covered: {empresa, url, sistema}. No link twice."""
    rows = [(_name(t), url.format(t), system) for key, system, url in BY_TOKEN for t in cfg.get(key, [])]
    rows += [(w["empresa"], f"https://{w['host']}/{w['site']}", "Workday") for w in cfg.get("workday", [])]
    companies = (cfg.get("gupy") or {}).get("empresas", [])
    rows += [(_name(t), f"https://{t}.gupy.io/", "Gupy") for t in companies]
    rows += [
        (e["empresa"], f"https://{e['host']}/careers", "Portal próprio") for e in cfg.get("eightfold", [])
    ]
    rows += [(company, url, "Portal próprio") for key, company, url in PORTALS if cfg.get(key)]
    rows += [(p["empresa"], p["url"], PAGE) for p in cfg.get("paginas_carreira", [])]
    sites: dict[str, dict[str, str]] = {}
    for company, url, system in rows:
        sites.setdefault(url, {"empresa": company[:80], "url": url, "sistema": system})
    return list(sites.values())
