"""Escolhe qual versão do currículo combina com a vaga e diz por quê."""

from dataclasses import dataclass

from atlas_vagas.perfil import Curriculo, Perfil
from atlas_vagas.texto import contem
from atlas_vagas.vaga import Vaga


@dataclass
class Escolha:
    curriculo: Curriculo
    motivo: str


def escolher(vaga: Vaga, perfil: Perfil) -> Escolha | None:
    if not perfil.curriculos:
        return None
    padrao = next((c for c in perfil.curriculos if c.padrao), perfil.curriculos[0])
    corpo = " ".join([vaga.descricao, *vaga.requisitos, *vaga.desejaveis])

    def pontos(c: Curriculo) -> tuple[int, list[str]]:
        no_titulo = [p for p in c.palavras if contem(p, vaga.titulo)]
        no_corpo = [p for p in c.palavras if p not in no_titulo and contem(p, corpo)]
        return 3 * len(no_titulo) + len(no_corpo), no_titulo + no_corpo

    placar = [(c, *pontos(c)) for c in perfil.curriculos]
    maior = max(total for _, total, _ in placar)
    empatados = [(c, palavras) for c, total, palavras in placar if total == maior]
    if maior == 0:
        return Escolha(padrao, "nenhuma palavra-chave apareceu; usei o currículo padrão")
    for c, palavras in empatados:
        if c is padrao or len(empatados) == 1:
            return Escolha(c, f"a vaga fala de {', '.join(palavras)}")
    c, palavras = empatados[0]
    return Escolha(c, f"empate; a vaga fala de {', '.join(palavras)}")
