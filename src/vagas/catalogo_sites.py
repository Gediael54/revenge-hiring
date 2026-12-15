"""A base de sites que o robô cobre, montada a partir do config, para mostrar na tela "Sites de carreira"."""
from __future__ import annotations

PAGINA = "Página (Claude)"

# nomes legíveis para tokens que não se explicam sozinhos
NOMES = {
    "abinbev": "AB InBev", "btgpactual": "BTG Pactual", "xpinc": "XP Inc.", "inter": "Banco Inter",
    "c6bank": "C6 Bank", "quintoandar": "QuintoAndar", "ebanx": "EBANX", "rdstation": "RD Station",
    "bancopan": "Banco PAN", "ifoodcarreiras": "iFood", "wildlifestudios": "Wildlife Studios",
    "gympass": "Wellhub (Gympass)", "knowbe4": "KnowBe4", "vtex": "VTEX", "ciandt": "CI&T", "bv": "banco BV",
    "a3data": "A3Data", "BoschGroup": "Bosch", "vemproitau": "Itaú", "pagseguro": "PagBank",
    "genteraizen": "Raízen", "hapvidandi": "Hapvida", "rededor": "Rede D'Or", "dasacorp": "Dasa",
    "magazineluiza": "Magazine Luiza", "contaazul": "Conta Azul", "remessaonline": "Remessa Online",
    "grupoboticario": "Grupo Boticário", "dtidigital": "dti digital", "vr": "VR", "nava": "NAVA",
    "kpmg": "KPMG", "devsavant": "DevSavant", "latamcent": "LatamCent", "searchapi": "SearchApi",
}


def _nome(token: str) -> str:
    return NOMES.get(token, token[:1].upper() + token[1:])


def sites_da_base(cfg: dict) -> list[dict]:
    """Uma linha por empresa ou página coberta: {empresa, url, sistema}. Sem repetir url."""
    s: list[dict] = []

    def add(empresa: str, url: str, sistema: str) -> None:
        s.append({"empresa": empresa[:80], "url": url, "sistema": sistema})

    for t in cfg.get("greenhouse", []):
        add(_nome(t), f"https://job-boards.greenhouse.io/{t}", "Greenhouse")
    for t in cfg.get("lever", []):
        add(_nome(t), f"https://jobs.lever.co/{t}", "Lever")
    for t in cfg.get("ashby", []):
        add(_nome(t), f"https://jobs.ashbyhq.com/{t}", "Ashby")
    for t in cfg.get("smartrecruiters", []):
        add(_nome(t), f"https://jobs.smartrecruiters.com/{t}", "SmartRecruiters")
    for t in cfg.get("inhire", []):
        add(_nome(t), f"https://{t}.inhire.app/vagas", "InHire")
    for t in cfg.get("workable", []):
        add(_nome(t), f"https://apply.workable.com/{t}/", "Workable")
    for t in cfg.get("recruitee", []):
        add(_nome(t), f"https://{t}.recruitee.com/", "Recruitee")
    for w in cfg.get("workday", []):
        add(w["empresa"], f"https://{w['host']}/{w['site']}", "Workday")
    for t in (cfg.get("gupy") or {}).get("empresas", []):
        add(_nome(t), f"https://{t}.gupy.io/", "Gupy")
    for e in cfg.get("eightfold", []):
        add(e["empresa"], f"https://{e['host']}/careers", "Portal próprio")
    if cfg.get("amazon"):
        add("Amazon", "https://www.amazon.jobs/en/search?country=BRA", "Portal próprio")
    if cfg.get("capgemini"):
        add("Capgemini", "https://careers.capgemini.com/", "Portal próprio")
    if cfg.get("ibm"):
        add("IBM", "https://www.ibm.com/br-pt/careers", "Portal próprio")
    for p in cfg.get("paginas_carreira", []):
        add(p["empresa"], p["url"], PAGINA)

    unicos: dict[str, dict] = {}
    for linha in s:
        unicos.setdefault(linha["url"], linha)
    return list(unicos.values())
