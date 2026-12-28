"""Banco de respostas: só devolve o que a própria pessoa escreveu e aprovou."""

import json
import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from atlas_vagas.texto import normalizar, raizes

MINIMO = 0.55

_PESSOAL = re.compile(
    r"\b(deficiencia|pcd|raca|cor ou raca|etnia|genero|orientacao sexual|sexualidade|religiao"
    r"|antecedentes|gravid\w+|filhos|estado civil|doenca|saude|laudo|cid|sindicato|partido)\b"
)
_DOCUMENTO = re.compile(
    r"\b(cpf|rg|cnh|pis|ctps|passaporte|titulo de eleitor|dados bancarios|conta bancaria|senha)\b"
)


class BancoInvalido(ValueError):
    """respostas.toml com erro de escrita."""


@dataclass
class Resposta:
    pergunta: str
    texto: str
    variacoes: list[str] = field(default_factory=list)


@dataclass
class Achado:
    tipo: str  # pronta | sem resposta | pessoal | documento
    texto: str = ""
    pergunta_do_banco: str = ""
    semelhanca: float = 0.0
    faltam: list[str] = field(default_factory=list)
    orientacao: str = ""


def carregar(caminho: Path) -> list[Resposta]:
    if not caminho.exists():
        return []
    try:
        dados = tomllib.loads(caminho.read_text(encoding="utf-8-sig"))
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as erro:
        raise BancoInvalido(f"Erro de escrita em {caminho.name}: {erro}") from erro
    lista = dados.get("respostas", [])
    if not isinstance(lista, list):
        raise BancoInvalido("Cada resposta precisa começar com [[respostas]].")
    return [
        Resposta(
            str(r.get("pergunta", "")).strip(),
            str(r.get("texto", "")).strip(),
            [str(v) for v in r.get("variacoes", [])],
        )
        for r in lista
    ]


def buscar(pergunta: str, banco: list[Resposta], valores: dict[str, str]) -> Achado:
    normal = normalizar(pergunta)
    if _DOCUMENTO.search(normal):
        orientacao = "A pessoa digita este campo. Não preencha nem guarde."
        return Achado("documento", orientacao=orientacao)

    melhor, semelhanca = None, 0.0
    alvo = raizes(pergunta)
    for resposta in banco:
        for texto in (resposta.pergunta, *resposta.variacoes):
            if (s := _semelhanca(alvo, raizes(texto))) > semelhanca:
                melhor, semelhanca = resposta, s

    if _PESSOAL.search(normal) and semelhanca < 0.99:
        return Achado("pessoal", orientacao="Decisão da pessoa: pergunte a ela, sem supor.")
    if melhor is None or semelhanca < MINIMO:
        return Achado(
            "sem resposta",
            semelhanca=round(semelhanca, 2),
            orientacao="Pergunte à pessoa e, se ela quiser, guarde a resposta no banco.",
        )
    if not melhor.texto:
        return Achado(
            "sem resposta",
            pergunta_do_banco=melhor.pergunta,
            semelhanca=round(semelhanca, 2),
            orientacao="A pergunta está no banco, mas a pessoa ainda não escreveu a resposta.",
        )
    texto = melhor.texto
    for nome, valor in valores.items():
        if valor:
            texto = texto.replace("{" + nome + "}", valor)
    return Achado(
        "pronta",
        texto,
        melhor.pergunta,
        round(semelhanca, 2),
        faltam=sorted(set(re.findall(r"\{(\w+)\}", texto))),
        orientacao="Adapte o tom à vaga sem acrescentar fatos.",
    )


def adicionar(caminho: Path, pergunta: str, texto: str) -> None:
    pergunta, texto = pergunta.strip(), texto.strip()
    if not pergunta or not texto:
        raise BancoInvalido("Informe a pergunta e a resposta.")
    if _DOCUMENTO.search(normalizar(pergunta)):
        raise BancoInvalido("Número de documento, senha e dado bancário não entram no banco.")
    if any(normalizar(r.pergunta) == normalizar(pergunta) and r.texto for r in carregar(caminho)):
        raise BancoInvalido(f"Essa pergunta já tem resposta. Edite {caminho.name}.")
    bloco = f"\n[[respostas]]\npergunta = {_toml(pergunta)}\ntexto = {_toml(texto)}\n"
    with caminho.open("a", encoding="utf-8", newline="\n") as arquivo:
        arquivo.write(bloco)


def _toml(texto: str) -> str:
    # Texto entre aspas em JSON é válido em TOML; só o DEL precisa de escape extra.
    return json.dumps(texto, ensure_ascii=False).replace("\x7f", "\\u007f")


def _semelhanca(a: set[str], b: set[str]) -> float:
    return 2 * len(a & b) / (len(a) + len(b)) if a and b else 0.0
