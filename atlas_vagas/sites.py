"""Um arquivo por site em `sites/`. O cabeçalho TOML diz ao código o que é permitido."""

import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote, quote_plus, urlsplit

from atlas_vagas.texto import normalizar

PASTA_PADRAO = Path(__file__).resolve().parent.parent / "sites"
POLITICAS = {
    "agente": "o agente envia depois da sua aprovação",
    "pessoa": "o agente preenche e você clica em enviar",
    "manual": "o agente só prepara os textos; você preenche e envia",
    "fora": "fica fora do Atlas Vagas",
}
_CAMPOS = {"id", "nome", "dominios", "envio", "login", "busca", "espaco", "conferido_em", "motivo"}


class SiteInvalido(ValueError):
    """Módulo de site com cabeçalho incompleto ou errado."""


@dataclass
class Site:
    id: str
    nome: str
    dominios: list[str]
    envio: str
    login: bool
    conferido_em: str
    busca: str = ""
    espaco: str = "+"
    motivo: str = ""
    arquivo: Path = field(default_factory=Path)

    def link_de_busca(self, termo: str) -> str:
        if self.espaco == "-":
            termo = quote("-".join(normalizar(termo).split()))
        else:
            termo = quote_plus(termo) if self.espaco == "+" else quote(termo)
        return self.busca.replace("{termo}", termo)


def ler(arquivo: Path) -> Site:
    texto = arquivo.read_text(encoding="utf-8-sig")
    partes = texto.split("+++")
    if len(partes) < 3 or partes[0].strip():
        raise SiteInvalido(f"{arquivo.name}: comece com um cabeçalho entre linhas +++.")
    try:
        dados = tomllib.loads(partes[1])
    except tomllib.TOMLDecodeError as erro:
        raise SiteInvalido(f"{arquivo.name}: {erro}") from erro
    if estranhos := set(dados) - _CAMPOS:
        raise SiteInvalido(f"{arquivo.name}: campo desconhecido {', '.join(sorted(estranhos))}.")
    for campo in ("id", "nome", "dominios", "envio", "login", "conferido_em"):
        if campo not in dados:
            raise SiteInvalido(f"{arquivo.name}: falta `{campo}`.")
    if dados["id"] != arquivo.stem:
        raise SiteInvalido(f"{arquivo.name}: o `id` precisa ser igual ao nome do arquivo.")
    if dados["envio"] not in POLITICAS:
        raise SiteInvalido(f"{arquivo.name}: `envio` precisa ser {', '.join(POLITICAS)}.")
    if dados["envio"] != "agente" and not dados.get("motivo"):
        raise SiteInvalido(f"{arquivo.name}: explique em `motivo` por que o agente não envia.")
    if not dados["dominios"] or not all("." in d and "/" not in d for d in dados["dominios"]):
        raise SiteInvalido(f"{arquivo.name}: `dominios` são só endereços, como gupy.io.")
    busca = dados.get("busca", "")
    if busca and not (busca.startswith("https://") and _pertence(busca, dados["dominios"])):
        raise SiteInvalido(f"{arquivo.name}: `busca` precisa ser https e do próprio site.")
    dados["conferido_em"] = str(dados["conferido_em"])
    return Site(**dados, arquivo=arquivo)


def carregar(*pastas: Path) -> list[Site]:
    """Módulos do projeto e da pessoa. Os dela só acrescentam: não afrouxam regra existente."""
    sites: dict[str, Site] = {}
    for pasta in (PASTA_PADRAO, *pastas):
        if not pasta.is_dir():
            continue
        for arquivo in sorted(pasta.glob("*.md")):
            if arquivo.name.startswith("_") or arquivo.name.lower() == "readme.md":
                continue
            site = ler(arquivo)
            if site.id in sites:
                raise SiteInvalido(f"{arquivo}: já existe um módulo {site.id}.")
            sites[site.id] = site
    return list(sites.values())


def do_link(link: str, sites: list[Site]) -> Site | None:
    return next((s for s in sites if _pertence(link, s.dominios)), None)


def politica(link: str, sites: list[Site]) -> str:
    """Quem envia, pelo endereço real da vaga. Vale a regra mais restritiva."""
    ordem = ("fora", "manual", "pessoa", "agente")
    achadas = [s.envio for s in sites if _pertence(link, s.dominios)]
    # Página própria da empresa, sem módulo: o agente preenche e a pessoa clica.
    return min(achadas, key=ordem.index) if achadas else "pessoa"


def _pertence(link: str, dominios: list[str]) -> bool:
    host = (urlsplit(link).hostname or "").lower()
    return any(host == d or host.endswith("." + d) for d in dominios)
