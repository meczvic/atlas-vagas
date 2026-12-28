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
    r"|antecedentes|gravid\w+|filhos|estado civil|doenca|saude|laudo|cid|sindicato|partido"
    r"|parentes?|parentesco|familiar(es)?|conflitos? de interesses?)\b"
)
_DOCUMENTO = re.compile(
    r"\b(cpf|rg|cnh|pis|ctps|passaporte|titulo de eleitor|dados bancarios|conta bancaria|senha"
    r"|orgao emissor|filiacao|nome (completo )?d[ao] (sua |seu )?(mae|pai))\b"
)
_PRETENSAO = re.compile(
    r"\b(pretens\w+|pretenc\w+|expectativas?)\b.{0,20}\b(salar\w+|remunerac\w+|bolsa)\b"
)
_SALARIO_ANTERIOR = re.compile(r"\b(atual|atuais|ultim[ao]s?|anterior(es)?)\b")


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


def buscar(
    pergunta: str,
    banco: list[Resposta],
    valores: dict[str, str],
    *,
    pretensao: float = 0,
    contrato: str = "",
) -> Achado:
    """`pretensao` vem do perfil e só é usada se a pessoa não escreveu a própria resposta."""
    normal = normalizar(pergunta)
    if _DOCUMENTO.search(normal):
        orientacao = "É cadastro ou documento: use `campos`. CPF e RG é a pessoa quem põe."
        return Achado("documento", orientacao=orientacao)

    melhor, semelhanca = None, 0.0
    alvo = raizes(pergunta)
    for resposta in banco:
        for texto in (resposta.pergunta, *resposta.variacoes):
            if (s := _semelhanca(alvo, raizes(texto))) > semelhanca:
                melhor, semelhanca = resposta, s

    if _PESSOAL.search(normal) and semelhanca < 0.99:
        return Achado("pessoal", orientacao="Decisão da pessoa: pergunte a ela, sem supor.")
    escrita = melhor is not None and semelhanca >= MINIMO and melhor.texto
    if not escrita and pretensao and _pede_pretensao(normal):
        return _da_pretensao(pretensao, contrato)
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


def _pede_pretensao(normal: str) -> bool:
    """Pergunta que junta último salário e pretensão precisa da pessoa: só metade está no perfil."""
    return bool(_PRETENSAO.search(normal)) and not _SALARIO_ANTERIOR.search(normal)


def _da_pretensao(valor: float, contrato: str) -> Achado:
    reais = f"{valor:,.2f}".translate(str.maketrans(",.", ".,"))
    orientacao = "Vem de [pretensao] no perfil. Se o anúncio traz faixa menor, avise a pessoa."
    if not contrato:
        orientacao += " O contrato não foi informado: confirme se é CLT ou PJ antes de usar."
    return Achado(
        "pronta",
        f"R$ {reais} por mês ({contrato})." if contrato else f"R$ {reais} por mês.",
        orientacao=orientacao,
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
