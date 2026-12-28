"""A vaga como o agente a leu. Entrada: JSON; o que faltar é inferido só quando é seguro."""

import base64
import json
import re
from dataclasses import asdict, dataclass, field, fields
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from atlas_vagas.texto import normalizar

SENIORIDADES = ("estagio", "junior", "pleno", "senior", "especialista")
MODALIDADES = ("remoto", "hibrido", "presencial")
CONTRATOS = ("clt", "pj", "estagio", "temporario", "freelance", "cooperado")
_ROTULOS = {
    "estagio": "estágio", "junior": "júnior", "senior": "sênior", "hibrido": "híbrido",
    "clt": "CLT", "pj": "PJ", "temporario": "temporário", "salario": "salário",
    "media": "média", "atencao": "atenção",
}  # fmt: skip


def rotulo(valor: str) -> str:
    """Como a pessoa lê: o código usa `hibrido`, a planilha mostra `híbrido`."""
    return _ROTULOS.get(valor, valor)


_SENIORIDADE = (
    ("estagio", r"\bestagi|\bintern(ship)?\b"),
    ("especialista", r"\bespecialista\b|\btech lead\b|\bstaff\b|\bprincipal\b"),
    ("junior", r"\bjunior\b|\bjr\b|\btrainee\b"),
    ("senior", r"\bsenior\b|\bsr\b"),
    ("pleno", r"\bpleno\b|\bpl\b|\bmid[- ]level\b"),
)
_MODALIDADE = (
    ("remoto", r"\bremot[oa]\b|\bhome ?office\b|\bwork from home\b|\b100% remote\b|\bremote\b"),
    ("hibrido", r"\bhibrid[oa]\b|\bhybrid\b"),
    ("presencial", r"\bpresencial\b|\bon-?site\b"),
)
_CONTRATO = (
    ("clt", r"\bclt\b|\b(vaga|contrato|contratacao) efetiv[oa]\b|^efetiv[oa]$"),
    ("pj", r"\bpj\b|\bpessoa juridica\b"),
    ("estagio", r"\bestagio\b"),
    ("temporario", r"\btemporari[oa]\b"),
    ("freelance", r"\bfreelance(r)?\b|\bfreela\b"),
    ("cooperado", r"\bcooperad[oa]\b"),
)
# "Acesso remoto" e "atendimento presencial" falam da tarefa, não de onde se trabalha.
_TAREFA = re.compile(
    r"\b(acesso|suporte|atendimento|assistencia|conexao|manutencao|treinamento|monitoramento)s?"
    r"( tecnic[oa])? (remot[oa]|presencial|presenciais)s?( e (remot[oa]|presencial))?\b"
)
# "Auxílio home office" é benefício: não diz onde se trabalha.
_BENEFICIO = re.compile(r"\b(auxilio|ajuda de custo|kit|verba)( (de|para|do))? home ?office\b")
_RASTREIO = re.compile(
    r"^(utm_.*|gclid|fbclid|ref|source|src|jobboardsource|origin|from|trk)$", re.IGNORECASE
)


class VagaInvalida(ValueError):
    """O JSON da vaga não tem o mínimo para avaliar."""


@dataclass
class Vaga:
    titulo: str
    empresa: str = ""
    link: str = ""
    site: str = ""
    local: str = ""
    modalidade: str = ""
    senioridade: str = ""
    contrato: str = ""
    salario_min: float | None = None
    salario_max: float | None = None
    descricao: str = ""
    requisitos: list[str] = field(default_factory=list)
    desejaveis: list[str] = field(default_factory=list)
    eliminatorios_nao_atendidos: list[str] = field(default_factory=list)
    contato_email: str = ""
    empresa_tem_site: bool | None = None
    publicada_em: str = ""

    @classmethod
    def de_dict(cls, dados: dict[str, Any]) -> "Vaga":
        if not isinstance(dados, dict):
            raise VagaInvalida("Cada vaga precisa ser um objeto JSON com ao menos `titulo`.")
        conhecidos = {f.name for f in fields(cls)}
        estranhos = sorted(set(dados) - conhecidos)
        if estranhos:
            raise VagaInvalida(
                f"Campo desconhecido na vaga: {', '.join(estranhos)}. "
                f"Use: {', '.join(sorted(conhecidos))}."
            )
        limpos = {k: v for k, v in dados.items() if v is not None}
        for nome in ("requisitos", "desejaveis", "eliminatorios_nao_atendidos"):
            valor = limpos.get(nome, [])
            if isinstance(valor, str):
                valor = [valor]
            if not isinstance(valor, list):
                raise VagaInvalida(f"`{nome}` precisa ser uma lista de textos.")
            limpos[nome] = [str(v).strip() for v in valor if str(v).strip()]
        for nome in ("salario_min", "salario_max"):
            if nome in limpos:
                limpos[nome] = ler_valor(limpos[nome])
        if "empresa_tem_site" in limpos and not isinstance(limpos["empresa_tem_site"], bool):
            raise VagaInvalida("`empresa_tem_site` precisa ser true, false ou null.")
        for f in fields(cls):
            if f.type is str and f.name in limpos:
                limpos[f.name] = str(limpos[f.name]).strip()
        if not limpos.get("titulo"):
            raise VagaInvalida("A vaga precisa de `titulo`.")
        vaga = cls(**limpos)
        vaga._completar()
        return vaga

    def _completar(self) -> None:
        # No título, "Suporte Remoto" fala da vaga; na descrição, fala da tarefa.
        descricao = _BENEFICIO.sub(" ", _TAREFA.sub(" ", normalizar(self.descricao)))
        tudo = f"{self.titulo}. {self.local}. {descricao}"
        self.modalidade = _canonico(self.modalidade, _MODALIDADE) or _unico(tudo, _MODALIDADE)
        # O título manda: a descrição costuma citar outros níveis ("apoiar juniores").
        self.senioridade = _canonico(self.senioridade, _SENIORIDADE) or _primeiro(
            self.titulo, _SENIORIDADE
        )
        self.contrato = _canonico(self.contrato, _CONTRATO) or _unico(tudo, _CONTRATO)

    def para_dict(self) -> dict[str, Any]:
        return asdict(self)


def ler_valor(valor: Any) -> float | None:
    """Aceita 3500, "3500", "R$ 3.500,00" e "3,5 mil". Sem número ("a combinar") é ausente."""
    if valor is None or valor == "":
        return None
    if isinstance(valor, bool):
        raise VagaInvalida("Salário precisa ser um número.")
    if isinstance(valor, int | float):
        return float(valor)
    texto = normalizar(str(valor)).replace("r$", "").strip()
    mil = bool(re.search(r"\d\s*(mil|k)\b", texto))
    achado = re.search(r"\d[\d.,]*", texto)
    if not achado:
        return None
    numero = achado.group().rstrip(".,")
    if "," in numero:
        numero = numero.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+", numero):
        numero = numero.replace(".", "")
    return float(numero) * (1000 if mil else 1)


def link_limpo(link: str) -> str:
    """Mesmo anúncio, mesmo link: sem rastreio, sem âncora e sem `www.`."""
    partes = urlsplit((link or "").strip())
    if not partes.netloc:
        return (link or "").strip()
    consulta = urlencode([(k, v) for k, v in parse_qsl(partes.query) if not _RASTREIO.match(k)])
    dominio = partes.netloc.lower().removeprefix("www.")
    caminho = partes.path.rstrip("/")
    if dominio.endswith(".gupy.io"):
        caminho = _caminho_gupy(caminho)
    return urlunsplit((partes.scheme.lower(), dominio, caminho, consulta, ""))


def _caminho_gupy(caminho: str) -> str:
    """`/job/<base64>` guarda o número da vaga e a origem do clique; só o número importa."""
    achado = re.fullmatch(r"/jobs?/([\w+=-]+)", caminho)
    if not achado:
        return caminho
    codigo = achado.group(1)
    if codigo.isdigit():
        return f"/job/{codigo}"
    try:
        dados = json.loads(base64.urlsafe_b64decode(codigo + "=" * (-len(codigo) % 4)))
        return f"/job/{int(dados['jobId'])}"
    except (ValueError, KeyError, TypeError):
        return caminho


def empresa_oculta(nome: str) -> bool:
    return normalizar(nome) in {"", "confidencial", "empresa confidencial", "nao informado"}


def chave(empresa: str, titulo: str, local: str) -> str:
    """Identifica a mesma vaga anunciada em sites diferentes."""
    cidade = re.split(r"[,/(]| - ", normalizar(local))[0].strip()
    limpa = [re.sub(r"[^a-z0-9+#]+", " ", normalizar(p)).strip() for p in (empresa, titulo, cidade)]
    return "|".join(limpa)


def canonica_senioridade(texto: str) -> str:
    return _canonico(texto, _SENIORIDADE)


def canonica_modalidade(texto: str) -> str:
    return _canonico(texto, _MODALIDADE)


def canonico_contrato(texto: str) -> str:
    return _canonico(texto, _CONTRATO)


def _achados(texto: str, regras: tuple[tuple[str, str], ...]) -> list[str]:
    normal = normalizar(texto)
    return [nome for nome, padrao in regras if re.search(padrao, normal)]


def _primeiro(texto: str, regras: tuple[tuple[str, str], ...]) -> str:
    achados = _achados(texto, regras)
    return achados[0] if achados else ""


def _unico(texto: str, regras: tuple[tuple[str, str], ...]) -> str:
    """Na dúvida fica vazio: dado ausente é melhor que dado errado."""
    achados = _achados(texto, regras)
    return achados[0] if len(achados) == 1 else ""


def _canonico(texto: str, regras: tuple[tuple[str, str], ...]) -> str:
    normal = normalizar(texto)
    if normal in {nome for nome, _ in regras}:
        return normal
    return _primeiro(texto, regras)
