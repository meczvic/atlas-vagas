"""Pessoa fictícia usada em todos os testes."""

import json
from pathlib import Path

import pytest

from atlas_vagas.cli import main
from atlas_vagas.perfil import Perfil, montar

PERFIL = {
    "pessoa": {"nome": "Ana Exemplo", "email": "ana@exemplo.com", "cidade": "Campinas, SP"},
    "busca": {
        "cargos": ["Analista de Suporte", "Desenvolvedor Python"],
        "modalidades": ["remoto", "híbrido"],
        "senioridades": ["júnior", "pleno"],
        "contratos": ["CLT"],
    },
    "habilidades": {
        "tenho": ["Python", "SQL", "Windows", "Linux"],
        "aprendendo": ["Docker"],
        "nao_tenho": ["Java"],
    },
    "pretensao": {"minimo": 3000, "pj": 5000},
    "filtros": {"palavras_bloqueadas": ["vendas"], "empresas_bloqueadas": ["Firma Ruim"]},
    "curriculos": [
        {"nome": "geral", "arquivo": "geral.pdf", "padrao": True},
        {"nome": "dev", "arquivo": "dev.pdf", "palavras": ["python", "desenvolvedor"]},
        {"nome": "suporte", "arquivo": "suporte.pdf", "palavras": ["suporte", "help desk"]},
    ],
}

TOML = """
[pessoa]
nome = "Ana Exemplo"
email = "ana@exemplo.com"
cidade = "Campinas, SP"
[busca]
cargos = ["Analista de Suporte"]
modalidades = ["remoto"]
senioridades = ["junior"]
[habilidades]
tenho = ["Windows", "Linux"]
[pretensao]
minimo = 3000
[envio]
limite_por_dia = 2
[[curriculos]]
nome = "suporte"
arquivo = "suporte.pdf"
palavras = ["suporte"]
"""


@pytest.fixture
def perfil() -> Perfil:
    return montar(PERFIL)


class Linha:
    """Roda o comando como o agente roda e devolve código e JSON."""

    def __init__(self, pasta: Path, capsys: pytest.CaptureFixture[str]) -> None:
        self.pasta, self.capsys = pasta, capsys

    def __call__(self, *args: str) -> tuple[int, object]:
        codigo = main([*args, "--json", "--pasta", str(self.pasta)])
        return codigo, json.loads(self.capsys.readouterr().out)

    def vaga(self, **dados: object) -> dict:
        base = {
            "titulo": "Analista de Suporte Júnior",
            "empresa": "Empresa Exemplo",
            "link": "https://exemplo.gupy.io/jobs/1",
            "modalidade": "remoto",
            "requisitos": ["Windows", "Linux"],
            "salario_max": 3500,
        }
        arquivo = self.pasta / "vagas" / "v.json"
        arquivo.write_text(json.dumps(base | dados, ensure_ascii=False), encoding="utf-8")
        codigo, saida = self("avaliar", str(arquivo), "--registrar")
        assert codigo == 0, saida
        return saida[0]


@pytest.fixture
def atlas(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> Linha:
    linha = Linha(tmp_path / "dados", capsys)
    assert linha("iniciar")[0] == 0
    (linha.pasta / "perfil.toml").write_text(TOML, encoding="utf-8")
    (linha.pasta / "curriculos" / "suporte.pdf").write_bytes(b"x")
    return linha
