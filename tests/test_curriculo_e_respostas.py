import tomllib
from pathlib import Path

import pytest

from atlas_vagas import respostas
from atlas_vagas.curriculo import escolher
from atlas_vagas.perfil import Perfil
from atlas_vagas.vaga import Vaga

BANCO = [
    respostas.Resposta(
        "Por que você quer trabalhar aqui?",
        "Quero atuar como {cargo} na {empresa}.",
        ["Qual sua motivação para esta vaga?"],
    ),
    respostas.Resposta("Quais são seus pontos fortes?", ""),
]


@pytest.mark.parametrize(
    ("titulo", "descricao", "nome"),
    [
        ("Analista de Suporte", "Scripts em Python", "suporte"),
        ("Desenvolvedor Python", "Dar suporte a clientes", "dev"),
        ("Recepcionista", "", "geral"),
    ],
)
def test_curriculo_pelo_titulo(perfil, titulo, descricao, nome):
    escolha = escolher(Vaga.de_dict({"titulo": titulo, "descricao": descricao}), perfil)
    assert escolha.curriculo.nome == nome and escolha.motivo


def test_sem_curriculo():
    assert escolher(Vaga.de_dict({"titulo": "x"}), Perfil()) is None


def test_resposta_pronta_troca_os_campos_e_avisa_o_que_faltou():
    a = respostas.buscar("Qual a sua motivação para a vaga?", BANCO, {"cargo": "Analista"})
    assert a.tipo == "pronta"
    assert a.texto == "Quero atuar como Analista na {empresa}."
    assert a.faltam == ["empresa"]


@pytest.mark.parametrize(
    ("pergunta", "tipo"),
    [
        ("Quais são os seus pontos fortes?", "sem resposta"),
        ("Você tem CNH categoria B e carro?", "documento"),
        ("Informe seu CPF", "documento"),
        ("Você é uma pessoa com deficiência?", "pessoal"),
        ("Qual sua identidade de gênero?", "pessoal"),
        ("Tem experiência com SAP?", "sem resposta"),
        ("???", "sem resposta"),
    ],
)
def test_nunca_inventa(pergunta, tipo):
    a = respostas.buscar(pergunta, BANCO, {})
    assert a.tipo == tipo and not a.texto and a.orientacao


def test_pergunta_pessoal_so_com_a_resposta_exata_da_pessoa():
    banco = [respostas.Resposta("Você é uma pessoa com deficiência?", "Não.")]
    assert respostas.buscar("Você é pessoa com deficiência?", banco, {}).texto == "Não."
    assert respostas.buscar("Tem laudo da deficiência?", banco, {}).tipo == "pessoal"


def test_guardar_preserva_o_texto_exato(tmp_path: Path):
    arquivo = tmp_path / "respostas.toml"
    texto = 'Usei "aspas",\nquebra de linha, \\ barra e emoji 🚀.\x7f'
    respostas.adicionar(arquivo, "Conte um caso", texto)
    respostas.adicionar(arquivo, "Outra", "b")
    assert [r["texto"] for r in tomllib.loads(arquivo.read_text("utf-8"))["respostas"]] == [
        texto,
        "b",
    ]
    with pytest.raises(respostas.BancoInvalido, match="já tem"):
        respostas.adicionar(arquivo, "conte um CASO", "x")
    with pytest.raises(respostas.BancoInvalido, match="documento"):
        respostas.adicionar(arquivo, "Qual seu CPF?", "x")
