"""Promessas do README que o código precisa cumprir."""

import ast
import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

from atlas_vagas import __version__, perfil, respostas, sites
from atlas_vagas.cli import montar_parser
from scripts.checar_privacidade import achar

RAIZ = Path(__file__).resolve().parent.parent


def test_nucleo_so_usa_biblioteca_padrao_e_nao_acessa_rede():
    rede = {"socket", "ssl", "http", "urllib.request", "ftplib", "smtplib", "asyncio", "webbrowser"}
    for arquivo in (RAIZ / "atlas_vagas").glob("*.py"):
        for no in ast.walk(ast.parse(arquivo.read_text(encoding="utf-8"))):
            nomes = []
            if isinstance(no, ast.Import):
                nomes = [a.name for a in no.names]
            elif isinstance(no, ast.ImportFrom):
                nomes = [no.module or ""]
            for nome in nomes:
                raiz = nome.split(".")[0]
                assert raiz == "atlas_vagas" or raiz in sys.stdlib_module_names, (arquivo, nome)
                assert raiz not in rede and nome not in rede, (arquivo, nome)


def test_modelos_estao_em_branco():
    p = perfil.carregar(RAIZ / "modelos" / "perfil.toml")
    assert len(p.faltando()) == 9 and p.pesos == perfil.PESOS_PADRAO
    assert all(not r.texto for r in respostas.carregar(RAIZ / "modelos" / "respostas.toml"))


def test_modulos_de_site():
    lista = {s.id: s for s in sites.carregar()}
    assert {"gupy", "indeed", "solides", "inhire"} <= set(lista)
    assert lista["indeed"].envio == "manual" and lista["linkedin"].envio == "fora"
    assert lista["vagas"].link_de_busca("Suporte Técnico").endswith("vagas-de-suporte-tecnico")
    for s in lista.values():
        corpo = s.arquivo.read_text(encoding="utf-8")
        assert s.envio == "fora" or "## Candidatar" in corpo, s.id


def test_modulo_da_pessoa_nao_afrouxa_regra(tmp_path):
    texto = (
        '+++\nid = "meu"\nnome = "Meu"\ndominios = ["indeed.com"]\nenvio = "agente"\n'
        "login = true\nconferido_em = 2027-01-01\n+++\n"
    )
    (tmp_path / "meu.md").write_text(texto, encoding="utf-8")
    lista = sites.carregar(tmp_path)
    assert sites.politica("https://br.indeed.com/x", lista) == "manual"
    (tmp_path / "meu.md").write_text(texto.replace('"meu"', '"outro"'), encoding="utf-8")
    with pytest.raises(sites.SiteInvalido):
        sites.carregar(tmp_path)


def test_dados_nunca_dentro_de_um_repositorio(tmp_path, atlas):
    (tmp_path / "repo" / ".git").mkdir(parents=True)
    atlas.pasta = tmp_path / "repo" / "dados"
    codigo, erro = atlas("iniciar")
    assert codigo == 2 and "repositório" in erro["erro"]
    assert not atlas.pasta.exists()


def test_iniciar_nao_sobrescreve(atlas):
    antes = (atlas.pasta / "perfil.toml").read_text(encoding="utf-8")
    assert atlas("iniciar")[1]["criados"] == []
    assert (atlas.pasta / "perfil.toml").read_text(encoding="utf-8") == antes


def test_comandos_citados_nas_skills_existem():
    acao = next(a for a in montar_parser()._actions if a.dest == "comando")
    citados = set()
    for arquivo in [*(RAIZ / "skills").rglob("*.md"), RAIZ / "README.md"]:
        citados |= set(re.findall(r'atlas\.py"? ([a-z-]+)', arquivo.read_text(encoding="utf-8")))
    assert citados and citados <= set(acao.choices)


def test_versoes_iguais():
    plugin = json.loads((RAIZ / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    projeto = tomllib.loads((RAIZ / "pyproject.toml").read_text(encoding="utf-8"))
    assert plugin["version"] == projeto["project"]["version"] == __version__


def test_exemplo_do_readme_funciona(tmp_path):
    comando = [sys.executable, str(RAIZ / "atlas.py")]
    dados = ["--pasta", str(tmp_path / "x")]
    subprocess.run([*comando, "iniciar", *dados], check=True)
    exemplo = RAIZ / "exemplos"
    (tmp_path / "x" / "perfil.toml").write_bytes((exemplo / "perfil.toml").read_bytes())
    saida = subprocess.run(
        [*comando, "avaliar", str(exemplo / "vagas.json"), *dados], check=True, capture_output=True
    ).stdout.decode("utf-8")
    assert "Nota" in saida and "suspeita" in saida


@pytest.mark.parametrize(
    ("texto", "tipo"),
    [
        ("meu cpf 529.982." + "247-25", "CPF"),  # em partes: o verificador também lê este arquivo
        ("ligue (19) " + "98123-4567", "telefone"),
        ("fulano" + "@provedor.net", "e-mail"),
        ("CEP 13010" + "-111", "CEP"),
        ("mora na rua tal", "privado"),
    ],
)
def test_verificador_acha_e_nao_repete_o_dado(texto, tipo):
    achados = achar(texto, ["rua tal"])
    assert any(tipo in a for a in achados)
    assert not any(p in " ".join(achados) for p in ("529", "98123", "fulano", "13010", "rua tal"))


def test_verificador_aceita_exemplos():
    assert achar("ana@exemplo.com (11) 90000-0000 000.000.000-00 00000-000", []) == []
