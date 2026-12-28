"""Relatório semanal: o que foi enviado, o que voltou e que tipo de vaga dá retorno."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta

from atlas_vagas.planilha import RECUSADA, Linha, escrever_data, ler_data

AMOSTRA_MINIMA = 5  # abaixo disso, porcentagem é sorte e não tendência
DIAS_PARA_RESPONDER = 7


@dataclass
class Grupo:
    nome: str
    enviadas: int
    respostas: int
    avancos: int

    @property
    def taxa(self) -> float:
        return self.avancos / self.enviadas if self.enviadas else 0.0


@dataclass
class Relatorio:
    inicio: date
    fim: date
    encontradas: int
    enviadas: int
    respostas: int
    entrevistas: int
    total_enviadas: int
    total_respostas: int
    aguardando: int  # enviadas há pouco tempo, ainda sem resposta
    grupos: dict[str, list[Grupo]]
    destaques: list[str]


def montar(linhas: list[Linha], fim: date, dias: int = 7) -> Relatorio:
    inicio = fim - timedelta(days=dias - 1)

    def no_periodo(coluna: str) -> int:
        return sum(1 for x in linhas if (d := ler_data(x[coluna])) and inicio <= d <= fim)

    enviadas = [x for x in linhas if (d := ler_data(x["enviada_em"])) and d <= fim]
    limite = fim - timedelta(days=DIAS_PARA_RESPONDER)
    # Só entra na comparação quem já teve tempo de receber resposta.
    maduras = [
        x
        for x in enviadas
        if x["resposta_em"] or ((d := ler_data(x["enviada_em"])) and d <= limite)
    ]
    grupos = {
        "Currículo usado": _agrupar(maduras, lambda x: x["curriculo"]),
        "Modalidade": _agrupar(maduras, lambda x: x["modalidade"]),
        "Senioridade": _agrupar(maduras, lambda x: x["senioridade"]),
        "Site": _agrupar(maduras, lambda x: x["site"]),
        "Nota": _agrupar(maduras, _faixa),
    }
    return Relatorio(
        inicio=inicio,
        fim=fim,
        encontradas=no_periodo("encontrada_em"),
        enviadas=no_periodo("enviada_em"),
        respostas=no_periodo("resposta_em"),
        entrevistas=no_periodo("entrevista_em"),
        total_enviadas=len(enviadas),
        total_respostas=sum(1 for x in enviadas if x["resposta_em"]),
        aguardando=len(enviadas) - len(maduras),
        grupos=grupos,
        destaques=_destaques(grupos),
    )


def _agrupar(linhas: list[Linha], nome: Callable[[Linha], str]) -> list[Grupo]:
    grupos: dict[str, Grupo] = {}
    for linha in linhas:
        rotulo = nome(linha) or "não informado"
        g = grupos.setdefault(rotulo, Grupo(rotulo, 0, 0, 0))
        g.enviadas += 1
        g.respostas += bool(linha["resposta_em"])
        # Recusa depois de entrevista conta como avanço: a vaga deu retorno.
        g.avancos += bool(linha["resposta_em"]) and (
            linha["status"] != RECUSADA or bool(linha["entrevista_em"])
        )
    return sorted(grupos.values(), key=lambda g: (-g.taxa, -g.enviadas, g.nome))


def _faixa(linha: Linha) -> str:
    try:
        nota = float(linha["nota"].replace(",", "."))
    except ValueError:
        return ""
    return "8 a 10" if nota >= 8 else "6 a 7,9" if nota >= 6 else "abaixo de 6"


def _destaques(grupos: dict[str, list[Grupo]]) -> list[str]:
    saida = []
    for tema, lista in grupos.items():
        validos = [g for g in lista if g.enviadas >= AMOSTRA_MINIMA and g.nome != "não informado"]
        if len(validos) < 2 or not validos[0].avancos or validos[0].taxa == validos[1].taxa:
            continue
        g = validos[0]
        saida.append(f"{tema}: {g.nome} dá mais retorno ({g.avancos} de {g.enviadas} avançaram).")
    return saida


def em_markdown(r: Relatorio, funil: dict[str, int]) -> str:
    partes = [
        f"# Semana de {escrever_data(r.inicio)} a {escrever_data(r.fim)}",
        f"- Vagas encontradas: **{r.encontradas}**\n- Candidaturas enviadas: **{r.enviadas}**\n"
        f"- Respostas recebidas: **{r.respostas}**\n- Entrevistas marcadas: **{r.entrevistas}**",
        "## Desde o início",
        f"{r.total_respostas} de {r.total_enviadas} candidaturas tiveram resposta. "
        + _aguardando(r.aguardando),
        "| Situação | Vagas |\n|---|---:|\n"
        + "\n".join(f"| {nome} | {n} |" for nome, n in funil.items() if n),
        "## O que dá mais retorno",
    ]
    if r.destaques:
        partes.append("\n".join(f"- {d}" for d in r.destaques))
    else:
        partes.append(
            f"Ainda não dá para dizer: preciso de pelo menos {AMOSTRA_MINIMA} candidaturas em dois "
            "grupos para comparar sem chutar."
        )
    for tema, lista in r.grupos.items():
        if lista:
            partes.append(
                f"### {tema}\n\n| Grupo | Enviadas | Respostas | Avançaram |\n"
                "|---|---:|---:|---:|\n"
                + "\n".join(
                    f"| {_celula(g.nome)} | {g.enviadas} | {g.respostas} | {g.avancos} |"
                    for g in lista
                )
            )
    return "\n\n".join(partes) + "\n"


def _aguardando(n: int) -> str:
    if not n:
        return ""
    quem, verbo = ("1 foi enviada", "entra") if n == 1 else (f"{n} foram enviadas", "entram")
    return f"{quem} há menos de {DIAS_PARA_RESPONDER} dias e ainda não {verbo} na comparação."


def _celula(texto: str) -> str:
    return texto.replace("|", "\\|")
