"""Lembra de cobrar resposta uma vez, com uma mensagem curta que a pessoa envia."""

from dataclasses import dataclass
from datetime import date

from atlas_vagas.planilha import ENVIADA, Linha, ler_data

ENCERRAR_APOS = 30


@dataclass
class Lembrete:
    linha: Linha
    dias: int
    mensagem: str  # vazia quando já passou da hora de insistir


def pendentes(linhas: list[Linha], hoje: date, dias: int, nome: str) -> list[Lembrete]:
    saida = []
    for linha in linhas:
        enviada = ler_data(linha["enviada_em"])
        if linha["status"] != ENVIADA or enviada is None:
            continue
        passados = (hoje - enviada).days
        if passados >= ENCERRAR_APOS:
            saida.append(Lembrete(linha, passados, ""))
        elif passados >= dias and not linha["followup_em"]:
            saida.append(Lembrete(linha, passados, mensagem(linha, nome)))
    return sorted(saida, key=lambda x: x.dias)


def mensagem(linha: Linha, nome: str) -> str:
    assinatura = f"\n\n{nome}" if nome else ""
    empresa = f" na {linha['empresa']}" if linha["empresa"] else ""
    return (
        f"Olá! Me candidatei à vaga de {linha['cargo']}{empresa} em {linha['enviada_em']} e sigo "
        "com interesse. O processo ainda está em andamento? Fico à disposição para conversar ou "
        f"enviar mais informações. Agradeço a atenção!{assinatura}"
    )
