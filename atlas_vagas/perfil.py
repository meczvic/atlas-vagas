"""Lê o perfil.toml da pessoa e explica, em português, o que está faltando ou errado."""

import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from atlas_vagas.vaga import (
    CONTRATOS,
    MODALIDADES,
    SENIORIDADES,
    canonica_modalidade,
    canonica_senioridade,
    canonico_contrato,
)

PESOS_PADRAO = {
    "habilidades": 30,
    "cargo": 20,
    "modalidade": 15,
    "senioridade": 15,
    "cidade": 10,
    "salario": 10,
}


_DOMINIO = re.compile(r"([a-z0-9]([a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}")
_AMPLOS = {f"{x}.br" for x in ("com", "org", "net", "gov", "edu", "ind", "app", "dev", "tec")}


class PerfilInvalido(ValueError):
    """Perfil ausente ou com erro que impede o uso."""


@dataclass
class Curriculo:
    nome: str
    arquivo: str
    palavras: list[str] = field(default_factory=list)
    padrao: bool = False


@dataclass
class Perfil:
    nome: str = ""
    email: str = ""
    telefone: str = ""
    cidade: str = ""
    cargos: list[str] = field(default_factory=list)
    cidades: list[str] = field(default_factory=list)
    modalidades: list[str] = field(default_factory=list)
    senioridades: list[str] = field(default_factory=list)
    contratos: list[str] = field(default_factory=list)
    tenho: list[str] = field(default_factory=list)
    aprendendo: list[str] = field(default_factory=list)
    nao_tenho: list[str] = field(default_factory=list)
    pretensao: dict[str, float] = field(default_factory=dict)
    corte: float = 7.0
    pesos: dict[str, float] = field(default_factory=lambda: dict(PESOS_PADRAO))
    palavras_bloqueadas: list[str] = field(default_factory=list)
    empresas_bloqueadas: list[str] = field(default_factory=list)
    descartar_fora_da_modalidade: bool = False
    descartar_abaixo_do_piso: bool = False
    limite_por_dia: int = 10
    dominios_confiaveis: list[str] = field(default_factory=list)
    dias_followup: int = 7
    sites: list[str] = field(default_factory=list)
    curriculos: list[Curriculo] = field(default_factory=list)

    def piso(self, contrato: str) -> float:
        return self.pretensao.get(contrato) or self.pretensao.get("minimo") or 0

    def faltando(self) -> list[str]:
        """O que ainda vale preencher, do mais ao menos importante."""
        checagens = (
            (self.nome, "seu nome ([pessoa] nome)"),
            (self.email, "seu e-mail ([pessoa] email)"),
            (self.cargos, "os cargos que você procura ([busca] cargos)"),
            (self.tenho, "as habilidades que você tem ([habilidades] tenho)"),
            (self.curriculos, "pelo menos um currículo ([[curriculos]])"),
            (self.cidade or self.cidades, "sua cidade ([pessoa] cidade)"),
            (self.modalidades, "as modalidades que aceita ([busca] modalidades)"),
            (self.senioridades, "a senioridade ([busca] senioridades)"),
            (any(self.pretensao.values()), "a pretensão salarial ([pretensao])"),
        )
        return [texto for valor, texto in checagens if not valor]


def carregar(caminho: Path) -> Perfil:
    if not caminho.exists():
        raise PerfilInvalido(f"Não achei o perfil em {caminho}. Rode `iniciar` para criar um.")
    try:
        dados = tomllib.loads(caminho.read_text(encoding="utf-8-sig"))
    except tomllib.TOMLDecodeError as erro:
        raise PerfilInvalido(f"Erro de escrita em {caminho.name}: {erro}") from erro
    except UnicodeDecodeError as erro:
        raise PerfilInvalido(f"{caminho.name} precisa ser salvo em UTF-8.") from erro
    return montar(dados)


def montar(dados: dict[str, Any]) -> Perfil:
    erros: list[str] = []
    secao = {
        nome: _tabela(dados, nome, erros)
        for nome in (
            "pessoa", "busca", "habilidades", "pretensao", "nota", "filtros", "envio", "followup",
        )
    }  # fmt: skip
    desconhecidas = set(dados) - set(secao) - {"versao", "curriculos"}
    if desconhecidas:
        erros.append(f"seção desconhecida: {', '.join(sorted(desconhecidas))}")

    pessoa, busca, nota = secao["pessoa"], secao["busca"], secao["nota"]
    filtros, habilidades = secao["filtros"], secao["habilidades"]

    pesos: dict[str, float] = dict(PESOS_PADRAO)
    for nome, valor in _tabela(nota, "pesos", erros).items():
        if nome not in PESOS_PADRAO:
            erros.append(f"[nota.pesos] não tem `{nome}`; use {', '.join(PESOS_PADRAO)}")
        elif not _numero(valor) or valor < 0:
            erros.append(f"[nota.pesos] {nome} precisa ser um número a partir de 0")
        else:
            pesos[nome] = valor
    if not sum(pesos.values()):
        erros.append("[nota.pesos] ao menos um peso precisa ser maior que 0")

    corte = nota.get("corte", 7.0)
    if not _numero(corte) or not 0 <= corte <= 10:
        erros.append("[nota] corte precisa estar entre 0 e 10")

    pretensao: dict[str, float] = {}
    for nome, valor in secao["pretensao"].items():
        if nome != "minimo" and nome not in CONTRATOS:
            erros.append(f"[pretensao] não tem `{nome}`; use minimo, {', '.join(CONTRATOS)}")
        elif not _numero(valor) or valor < 0:
            erros.append(f"[pretensao] {nome} precisa ser só número, sem R$ nem ponto de milhar")
        else:
            pretensao[nome] = float(valor)

    curriculos: list[Curriculo] = []
    lista = dados.get("curriculos", [])
    if not isinstance(lista, list):
        erros.append("currículos precisam começar com [[curriculos]], com dois colchetes")
        lista = []
    for i, item in enumerate(lista, 1):
        nome, arquivo = str(item.get("nome", "")).strip(), str(item.get("arquivo", "")).strip()
        if not nome and not arquivo:
            continue
        if not nome or not arquivo:
            erros.append(f"currículo {i} precisa de `nome` e `arquivo`")
            continue
        palavras = _lista(item, "palavras", erros, f"currículo {nome}")
        curriculos.append(Curriculo(nome, arquivo, palavras, bool(item.get("padrao", False))))
    if len({c.nome for c in curriculos}) != len(curriculos):
        erros.append("há dois currículos com o mesmo nome")

    confiaveis = [
        d.lower() for d in _lista(secao["envio"], "dominios_confiaveis", erros, "[envio]")
    ]
    for dominio in confiaveis:
        if not _DOMINIO.fullmatch(dominio) or dominio in _AMPLOS:
            erros.append(f"[envio] dominios_confiaveis: {dominio!r} não é o domínio de uma empresa")

    perfil = Perfil(
        nome=_texto(pessoa, "nome"),
        email=_texto(pessoa, "email"),
        telefone=_texto(pessoa, "telefone"),
        cidade=_texto(pessoa, "cidade"),
        cargos=_lista(busca, "cargos", erros, "[busca]"),
        cidades=_lista(busca, "cidades", erros, "[busca]"),
        modalidades=_opcoes(busca, "modalidades", canonica_modalidade, MODALIDADES, erros),
        senioridades=_opcoes(busca, "senioridades", canonica_senioridade, SENIORIDADES, erros),
        contratos=_opcoes(busca, "contratos", canonico_contrato, CONTRATOS, erros),
        tenho=_lista(habilidades, "tenho", erros, "[habilidades]"),
        aprendendo=_lista(habilidades, "aprendendo", erros, "[habilidades]"),
        nao_tenho=_lista(habilidades, "nao_tenho", erros, "[habilidades]"),
        pretensao=pretensao,
        corte=float(corte) if _numero(corte) else 7.0,
        pesos=pesos,
        palavras_bloqueadas=_lista(filtros, "palavras_bloqueadas", erros, "[filtros]"),
        empresas_bloqueadas=_lista(filtros, "empresas_bloqueadas", erros, "[filtros]"),
        descartar_fora_da_modalidade=_sim_nao(filtros, "descartar_fora_da_modalidade", erros),
        descartar_abaixo_do_piso=_sim_nao(filtros, "descartar_abaixo_do_piso", erros),
        limite_por_dia=_inteiro(secao["envio"], "limite_por_dia", 10, erros),
        dominios_confiaveis=confiaveis,
        dias_followup=_inteiro(secao["followup"], "dias", 7, erros),
        sites=_lista(busca, "sites", erros, "[busca]"),
        curriculos=curriculos,
    )
    if erros:
        raise PerfilInvalido("Corrija o perfil:\n- " + "\n- ".join(erros))
    return perfil


def _tabela(dados: dict[str, Any], nome: str, erros: list[str]) -> dict[str, Any]:
    valor = dados.get(nome, {})
    if not isinstance(valor, dict):
        erros.append(f"[{nome}] precisa ser uma seção")
        return {}
    return valor


def _numero(valor: Any) -> bool:
    return isinstance(valor, int | float) and not isinstance(valor, bool)


def _texto(dados: dict[str, Any], nome: str) -> str:
    return str(dados.get(nome, "")).strip()


def _lista(dados: dict[str, Any], nome: str, erros: list[str], onde: str) -> list[str]:
    valor = dados.get(nome, [])
    if not isinstance(valor, list) or not all(isinstance(v, str) for v in valor):
        erros.append(f'{onde} {nome} precisa ser uma lista, como ["a", "b"]')
        return []
    return [v.strip() for v in valor if v.strip()]


def _opcoes(
    dados: dict[str, Any], nome: str, canonizar: Any, validas: tuple[str, ...], erros: list[str]
) -> list[str]:
    saida = []
    for texto in _lista(dados, nome, erros, "[busca]"):
        opcao = canonizar(texto)
        if opcao:
            saida.append(opcao)
        else:
            erros.append(f"[busca] {nome}: não conheço {texto!r}; use {', '.join(validas)}")
    return saida


def _sim_nao(dados: dict[str, Any], nome: str, erros: list[str]) -> bool:
    valor = dados.get(nome, False)
    if not isinstance(valor, bool):
        erros.append(f"[filtros] {nome} precisa ser true ou false")
        return False
    return valor


def _inteiro(dados: dict[str, Any], nome: str, padrao: int, erros: list[str]) -> int:
    valor = dados.get(nome, padrao)
    if not isinstance(valor, int) or isinstance(valor, bool) or valor < 1:
        erros.append(f"{nome} precisa ser um número inteiro a partir de 1")
        return padrao
    return valor
