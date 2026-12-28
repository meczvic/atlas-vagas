"""Cadastro protegido. Todos os dados aqui são inventados."""

import json
import sys

import pytest

from atlas_vagas import area_de_transferencia, cadastro, cofre, sites
from atlas_vagas.cli import main
from atlas_vagas.perfil import PerfilInvalido, montar

# Montados em partes: o verificador de privacidade também lê este arquivo.
CPF = "529982" + "24725"
CPF_COM_PONTOS = "529.982." + "247-25"
CEP = "13010" + "111"
RG = "11.222.333-X"
FICTICIOS = {
    "nascimento": "31/01/1999",
    "cep": CEP,
    "endereco": "Rua Inventada",
    "numero": "10",
    "bairro": "Centro",
    "estado": "sp",
    "nome_mae": "Bia Exemplo",
    "orgao_emissor": "SSP",
}
PAGINA = "https://exemplo.gupy.io/candidates/applications/1"


class CifraDeTeste:
    """Troca os bytes para o teste rodar em qualquer sistema. Não protege nada."""

    def fechar(self, dados: bytes) -> bytes:
        return bytes(b ^ 0x5A for b in dados)

    abrir = fechar


@pytest.fixture
def guardado(atlas, monkeypatch):
    monkeypatch.setattr(cofre, "cifra_do_sistema", CifraDeTeste)
    c = cofre.Cofre(atlas.pasta / cofre.ARQUIVO)
    for campo, valor in {**FICTICIOS, "cpf": CPF, "rg": RG}.items():
        c.guardar(campo, valor)
    atlas.id = atlas.vaga()["id"]
    atlas("aprovar", atlas.id)
    return atlas


def pedir(atlas, campos, pagina=PAGINA, *extra):
    arquivo = atlas.pasta / "vagas" / "campos.json"
    arquivo.write_text(json.dumps(campos, ensure_ascii=False), encoding="utf-8")
    return atlas("campos", str(arquivo), "--id", atlas.id, "--pagina", pagina, *extra)


# --- reconhecer ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("rotulo", "campo"),
    [
        ("CPF", "cpf"),
        ("1. Por favor, nos informe o seu CPF:  *", "cpf"),
        ("Cadastro de Pessoa Física", "cpf"),
        ("Número do CPF (somente números)", "cpf"),
        ("RG", "rg"),
        ("Registro Geral", "rg"),
        ("Carteira de Identidade", "rg"),
        ("Órgão expedidor", "orgao_emissor"),
        ("Órgão emissor do RG", "orgao_emissor"),
        ("UF de emissão", "uf_emissor"),
        ("Data de expedição", "data_emissao"),
        ("Data de emissão do RG", "data_emissao"),
        ("Nome completo", "nome"),
        ("Nome da mãe:", "nome_mae"),
        ("Data de nascimento", "nascimento"),
        ("Data de nascimento (DD/MM/AAAA)", "nascimento"),
        ("CPF / Cadastro de Pessoa Física", "cpf"),
        ("Estado/UF", "estado"),
        ("CEP", "cep"),
        ("Logradouro", "endereco"),
        ("Estado", "estado"),
        ("Celular com DDD", "telefone"),
        ("Qual é o seu e-mail?", "email"),
    ],
)
def test_reconhece_os_nomes_do_campo(rotulo, campo):
    assert cadastro.reconhecer(rotulo).campo == campo


@pytest.mark.parametrize(
    ("rotulo", "tipo"),
    [
        ("Documento de identificação", "documento"),
        ("CPF do cônjuge", "documento"),
        ("CNH", "documento"),
        ("RG e órgão emissor", "documento"),
        ("Agência e conta bancária", "proibido"),
        ("Senha", "proibido"),
        ("Código de verificação", "proibido"),
        ("Número do cartão de crédito", "proibido"),
        ("RG / Órgão emissor", "documento"),
        ("CPF ou RG", "documento"),
        ("Órgão emissor e UF", "desconhecido"),
        ("Cidade/UF", "desconhecido"),
        ("Estado civil", "desconhecido"),
        ("Identidade de gênero", "desconhecido"),
        ("Nome da empresa atual", "desconhecido"),
        ("Nome social", "desconhecido"),
        ("Telefone de emergência", "desconhecido"),
        ("E-mail do seu gestor", "desconhecido"),
        ("Cidade onde quer trabalhar", "desconhecido"),
        ("", "desconhecido"),
    ],
)
def test_parecido_nao_e_igual(rotulo, tipo):
    achado = cadastro.reconhecer(rotulo)
    assert achado.tipo == tipo and not achado.campo


# --- máscaras -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("campo", "valor", "pedido", "esperado"),
    [
        ("cpf", CPF, {}, CPF_COM_PONTOS),
        ("cpf", CPF, {"tamanho": 11}, CPF),
        ("cpf", CPF, {"mascara": "999.999.999-99"}, CPF_COM_PONTOS),
        ("cpf", CPF, {"mascara": "00000000000"}, CPF),
        ("cpf", CPF, {"tipo": "number"}, CPF),
        ("cpf", CPF, {"tamanho": 5}, None),
        ("cpf", CPF, {"mascara": "99999" + "-999"}, None),
        ("cep", CEP, {}, "13010" + "-111"),
        ("cep", CEP, {"tamanho": 8}, CEP),
        ("telefone", "11900000000", {}, "(11) 90000-0000"),
        ("telefone", "11900000000", {"mascara": "+55 (99) 99999-9999"}, "+55 (11) 90000-0000"),
        ("telefone", "11900000000", {"mascara": "99 99999 9999"}, "11 90000 0000"),
        ("telefone", "11900000000", {"mascara": "(99) 9999-9999"}, None),
        ("nascimento", "1999-01-31", {}, "31/01/1999"),
        ("nascimento", "1999-01-31", {"tipo": "date"}, "1999-01-31"),
        ("nascimento", "1999-01-31", {"mascara": "MM/DD/YYYY"}, "01/31/1999"),
        ("nascimento", "1999-01-31", {"mascara": "dd-mm-aaaa"}, "31-01-1999"),
        ("rg", "11.222.333-X", {"tamanho": 9}, "11222333X"),
        ("endereco", "Rua Inventada", {"tamanho": 5}, None),
    ],
)
def test_mascaras(campo, valor, pedido, esperado):
    assert cadastro.formatar(campo, valor, **pedido) == esperado


@pytest.mark.parametrize(
    ("campo", "valor"),
    [
        ("cpf", "111.111.111-11"),
        ("cpf", CPF[:-1] + "0"),
        ("cep", "123"),
        ("estado", "XX"),
        ("nascimento", "31/02/1999"),
        ("nascimento", "01/01/2999"),
        ("inventado", "x"),
        ("endereco", "  "),
    ],
)
def test_recusa_valor_errado_sem_repetir_o_valor(campo, valor):
    with pytest.raises(cadastro.CadastroInvalido) as erro:
        cadastro.limpar(campo, valor)
    assert campo == "inventado" or valor.strip() == "" or valor not in str(erro.value)


# --- página ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("pagina", "trecho"),
    [
        ("http://exemplo.gupy.io/x", "https"),
        ("https://gupy.io.golpe.com/x", "não reconheci"),
        ("https://gupy-vagas.com/x", "não reconheci"),
        ("https://gupy.io@golpe.exemplo.com/x", "suspeito"),
        ("https://10.0.0.1/x", "suspeito"),
        ("https://xn--gpy-hoa.io/x", "suspeito"),
        ("https://exemplo.gupy.io:8443/x", "suspeito"),
        ("https://br.indeed.com/x", "não preenche"),
        ("https://www.linkedin.com/x", "não preenche"),
        ("https://[quebrado", "suspeito"),
        ("", "https"),
    ],
)
def test_pagina_suspeita_nao_recebe_nada(guardado, pagina, trecho):
    codigo, saida = pedir(guardado, [{"rotulo": "CEP"}], pagina)
    assert codigo == 2 and trecho in saida["erro"]
    assert CEP not in json.dumps(saida)


def test_site_da_empresa_so_depois_que_a_pessoa_confia(guardado):
    pagina = "https://vagas.empresa-exemplo.com.br/form"
    assert pedir(guardado, [{"rotulo": "CEP"}], pagina)[0] == 2
    perfil = guardado.pasta / "perfil.toml"
    texto = perfil.read_text("utf-8").replace(
        "limite_por_dia = 2", 'limite_por_dia = 2\ndominios_confiaveis = ["empresa-exemplo.com.br"]'
    )
    perfil.write_text(texto, encoding="utf-8")
    assert pedir(guardado, [{"rotulo": "CEP"}], pagina)[0] == 0
    assert pedir(guardado, [{"rotulo": "CEP"}], "https://xempresa-exemplo.com.br/")[0] == 2


@pytest.mark.parametrize("dominio", ["com.br", "com", "https://a.com", "*.a.com", "a.com/x"])
def test_dominio_confiavel_nao_pode_ser_amplo(dominio):
    with pytest.raises(PerfilInvalido):
        montar({"envio": {"dominios_confiaveis": [dominio]}})


def test_confianca_nao_afrouxa_site_conhecido():
    with pytest.raises(cadastro.PaginaRecusada):
        cadastro.conferir_pagina("https://br.indeed.com/x", sites.carregar(), ["indeed.com"])


def test_so_vaga_aprovada(guardado):
    guardado.id = guardado.vaga(titulo="Técnico de Suporte", link="https://b.gupy.io/2")["id"]
    codigo, saida = pedir(guardado, [{"rotulo": "CEP"}])
    assert codigo == 2 and "aprov" in saida["erro"]


# --- preencher ---------------------------------------------------------------------


def test_preenche_o_cadastro_sem_perguntar_de_novo(guardado):
    rotulos = ["Nome completo", "E-mail", "Data de nascimento", "CEP", "Rua", "Número", "Bairro",
               "Cidade", "UF", "Nome da mãe", "Órgão emissor"]  # fmt: skip
    for _ in range(2):
        codigo, saida = pedir(guardado, [{"rotulo": r, "obrigatorio": True} for r in rotulos])
        assert codigo == 0 and not saida["pendencias"] and not saida["parar"]
        assert [c["valor"] for c in saida["campos"]] == [
            "Ana Exemplo", "ana@exemplo.com", "31/01/1999", "13010" + "-111", "Rua Inventada",
            "10", "Centro", "Campinas", "SP", "Bia Exemplo", "SSP",
        ]  # fmt: skip


def test_documento_nunca_sai_para_o_agente(guardado):
    codigo, saida = pedir(guardado, [{"rotulo": "CPF"}, {"rotulo": "Carteira de identidade"}])
    texto = json.dumps(saida)
    assert codigo == 0 and saida["documentos"] == ["CPF", "Carteira de identidade"]
    assert all(c["situacao"] == "documento" and not c["valor"] for c in saida["campos"])
    assert "copiar cpf" in texto and "copiar rg" in texto
    assert CPF not in texto and CPF_COM_PONTOS not in texto and RG not in texto


def test_documento_ainda_nao_guardado_ensina_o_cofre(guardado):
    cofre.Cofre(guardado.pasta / cofre.ARQUIVO).apagar("cpf")
    campos = pedir(guardado, [{"rotulo": "CPF"}, {"rotulo": "CNH"}])[1]["campos"]
    assert "`cadastro`" in campos[0]["orientacao"] and "`" not in campos[1]["orientacao"]


def test_o_que_falta_vira_pendencia_e_nao_invencao(guardado):
    codigo, saida = pedir(
        guardado,
        [
            {"rotulo": "Complemento"},
            {"rotulo": "Data de emissão do RG", "obrigatorio": True},
            {"rotulo": "Contato de emergência", "obrigatorio": True},
        ],
    )
    assert codigo == 0 and all(not c["valor"] for c in saida["campos"])
    assert [c["situacao"] for c in saida["campos"]] == ["falta", "falta", "desconhecido"]
    assert saida["pendencias"] == ["Data de emissão do RG", "Contato de emergência"]


def valores(atlas, *rotulos):
    saida = pedir(atlas, [{"rotulo": r} for r in rotulos])[1]
    return [c["valor"] or c["situacao"] for c in saida["campos"]]


def test_nome_separado_nao_recebe_o_nome_inteiro(guardado):
    assert valores(guardado, "Nome", "Sobrenome") == ["falta", "falta"]
    c = cofre.Cofre(guardado.pasta / cofre.ARQUIVO)
    c.guardar("primeiro_nome", "Ana")
    c.guardar("sobrenome", "Exemplo")
    assert valores(guardado, "Nome", "Sobrenome") == ["Ana", "Exemplo"]
    assert valores(guardado, "Nome") == ["Ana Exemplo"]
    assert valores(guardado, "Primeiro nome") == ["Ana"]


def test_ddd_separado(guardado):
    perfil = guardado.pasta / "perfil.toml"
    texto = perfil.read_text("utf-8").replace("[busca]", 'telefone = "11900000000"\n[busca]')
    perfil.write_text(texto, encoding="utf-8")
    assert valores(guardado, "DDD", "Celular") == ["11", "90000-0000"]
    assert valores(guardado, "Celular") == ["(11) 90000-0000"]


def test_endereco_em_um_campo_ou_em_varios(guardado):
    completo = f"Rua Inventada, 10, Centro, Campinas, SP, CEP {CEP[:5]}-{CEP[5:]}"
    assert valores(guardado, "Endereço completo") == [completo]
    assert valores(guardado, "Endereço") == ["Rua Inventada, 10"]
    assert valores(guardado, "Endereço", "Número") == ["Rua Inventada", "10"]
    cofre.Cofre(guardado.pasta / cofre.ARQUIVO).apagar("numero")
    assert valores(guardado, "Endereço completo", "Rua") == ["falta", "Rua Inventada"]


def test_numero_sozinho_so_vale_junto_do_endereco(guardado):
    assert pedir(guardado, [{"rotulo": "Número"}])[1]["campos"][0]["situacao"] == "desconhecido"


def test_pedido_incomum_interrompe_e_nao_entrega_nada(guardado):
    codigo, saida = pedir(guardado, [{"rotulo": "CEP"}, {"rotulo": "Número do cartão de crédito"}])
    assert codigo == 0 and saida["parar"] and "cartão" in saida["motivo"]
    assert all(not c["valor"] for c in saida["campos"])


def test_campo_que_nao_cabe_fica_em_branco(guardado):
    campo = pedir(guardado, [{"rotulo": "CEP", "tamanho": 3}])[1]["campos"][0]
    assert campo["situacao"] == "incompativel" and not campo["valor"]


def test_conferir_diz_se_entrou_certo_sem_repetir_o_valor(guardado):
    codigo, saida = pedir(
        guardado,
        [
            {"rotulo": "CEP", "valor": CEP},
            {"rotulo": "Rua", "valor": "Rua Errada"},
            {"rotulo": "Bairro", "valor": ""},
            {"rotulo": "CPF"},
        ],
        PAGINA,
        "--conferir",
    )
    situacoes = [c["situacao"] for c in saida["campos"]]
    assert codigo == 0 and situacoes == ["certo", "diferente", "vazio", "documento"]
    assert "Rua" not in json.dumps([c["valor"] for c in saida["campos"]])
    assert CEP not in json.dumps(saida)


@pytest.mark.parametrize("ruim", [{"rotulo": "CEP"}, [{"nome": "CEP"}], ["CEP"], []])
def test_pedido_mal_escrito(guardado, ruim):
    assert pedir(guardado, ruim)[0] == 2


# --- nada vaza -----------------------------------------------------------------------


def test_saida_em_texto_nao_mostra_valores(guardado, capsys):
    arquivo = guardado.pasta / "vagas" / "campos.json"
    arquivo.write_text(json.dumps([{"rotulo": r} for r in ("CEP", "Rua", "CPF")]), "utf-8")
    base = ["--id", guardado.id, "--pagina", PAGINA, "--pasta", str(guardado.pasta)]
    assert main(["campos", str(arquivo), *base]) == 0
    tudo = "".join(capsys.readouterr())
    assert "CEP" in tudo
    assert not any(x in tudo for x in ("13010", "Inventada", CPF, CPF_COM_PONTOS))


def test_cofre_nao_guarda_texto_aberto_nem_vaza_no_repr(guardado):
    c = cofre.Cofre(guardado.pasta / cofre.ARQUIVO)
    bruto = (guardado.pasta / cofre.ARQUIVO).read_text("utf-8")
    assert not any(x in bruto + repr(c) for x in (CPF, "11222333", CEP, "Inventada", "Bia"))


def test_checar_mostra_so_os_nomes_dos_campos(guardado):
    saida = guardado("checar")[1]
    assert {"cpf", "cep"} <= set(saida["cadastro"])
    assert CPF not in json.dumps(saida) and "Inventada" not in json.dumps(saida)


def test_planilha_recusa_cpf_no_motivo(guardado):
    for comando in (["marcar", guardado.id, "pendente"], ["pular", guardado.id]):
        codigo, saida = guardado(*comando, "--motivo", f"faltou o cpf {CPF_COM_PONTOS}")
        assert codigo == 2 and CPF_COM_PONTOS not in saida["erro"]
    assert CPF_COM_PONTOS not in (guardado.pasta / "planilha.csv").read_text("utf-8-sig")


def test_cofre_nunca_dentro_de_repositorio(tmp_path, atlas, monkeypatch):
    monkeypatch.setattr(cofre, "cifra_do_sistema", CifraDeTeste)
    (tmp_path / "repo" / ".git").mkdir(parents=True)
    with pytest.raises(ValueError, match="repositório"):
        cofre.Cofre(tmp_path / "repo" / cofre.ARQUIVO).guardar("cep", CEP)


def test_cofre_estragado_ou_de_outra_conta(guardado):
    arquivo = guardado.pasta / cofre.ARQUIVO
    arquivo.write_text("{", encoding="utf-8")
    assert pedir(guardado, [{"rotulo": "CEP"}])[0] == 2


def test_sem_cofre_o_perfil_ainda_preenche(atlas):
    atlas.id = atlas.vaga()["id"]
    atlas("aprovar", atlas.id)
    saida = pedir(atlas, [{"rotulo": "E-mail"}, {"rotulo": "CEP"}])[1]
    assert [c["situacao"] for c in saida["campos"]] == ["pronto", "falta"]


# --- só a pessoa -----------------------------------------------------------------------


def test_agente_guarda_cadastro_mas_nao_documento(guardado):
    arquivo = guardado.pasta / "vagas" / "novo.json"
    arquivo.write_text(json.dumps({"complemento": "Casa 2"}), encoding="utf-8")
    codigo, saida = guardado("guardar-cadastro", str(arquivo))
    assert codigo == 0 and saida == {"guardados": ["complemento"]}
    arquivo.write_text(json.dumps({"bairro": "Outro", "cpf": CPF}), encoding="utf-8")
    codigo, saida = guardado("guardar-cadastro", str(arquivo))
    assert codigo == 2 and CPF not in json.dumps(saida)
    assert cofre.Cofre(guardado.pasta / cofre.ARQUIVO).ler("bairro") == "Centro"


@pytest.mark.parametrize("comando", [["cadastro"], ["copiar", "cpf", "--pagina", PAGINA]])
def test_sem_a_pessoa_no_terminal_nao_roda(guardado, comando, monkeypatch):
    monkeypatch.setattr(sys.stdin, "isatty", lambda: False, raising=False)
    codigo, saida = guardado(*comando)
    assert codigo == 2 and "terminal" in saida["erro"] and CPF not in json.dumps(saida)


@pytest.fixture
def pessoa(guardado, monkeypatch):
    """Finge a pessoa no terminal e uma área de transferência só do teste."""
    guardado.copiados = []
    monkeypatch.setattr("atlas_vagas.cli._exigir_pessoa", lambda: None)
    monkeypatch.setattr(area_de_transferencia, "copiar_por", guardado.copiados.append)
    return guardado


def test_pessoa_copia_com_um_sim(pessoa, monkeypatch, capsys):
    monkeypatch.setattr("builtins.input", lambda _: "s")
    base = ["--pagina", PAGINA, "--pasta", str(pessoa.pasta)]
    assert main(["copiar", "cpf", *base]) == 0
    assert main(["copiar", "cpf", "--so-numeros", *base]) == 0
    assert pessoa.copiados == [CPF_COM_PONTOS, CPF]
    tudo = "".join(capsys.readouterr())
    assert "exemplo.gupy.io" in tudo and CPF not in tudo and CPF_COM_PONTOS not in tudo


@pytest.mark.parametrize(("resposta", "pagina"), [("", PAGINA), ("s", "https://gupy.io.golpe.com")])
def test_copiar_sem_sim_ou_em_pagina_suspeita(pessoa, monkeypatch, resposta, pagina):
    monkeypatch.setattr("builtins.input", lambda _: resposta)
    assert main(["copiar", "cpf", "--pagina", pagina, "--pasta", str(pessoa.pasta)]) == 2
    assert pessoa.copiados == []


def test_pessoa_guarda_escondido_e_enter_mantem(pessoa, monkeypatch, capsys):
    novos = {"CPF": "", "RG": "44.555.666-7"}
    monkeypatch.setattr("getpass.getpass", lambda t: next(
        (v for k, v in novos.items() if t.startswith(k)), ""))  # fmt: skip
    monkeypatch.setattr("builtins.input", lambda _: "")
    assert main(["cadastro", "--pasta", str(pessoa.pasta)]) == 0
    c = cofre.Cofre(pessoa.pasta / cofre.ARQUIVO)
    assert c.ler("rg") == "44.555.666-7" and c.ler("cpf") == CPF
    assert "555" not in "".join(capsys.readouterr())


def test_pessoa_apaga_um_campo(pessoa):
    assert main(["cadastro", "--apagar", "rg", "--pasta", str(pessoa.pasta)]) == 0
    assert "rg" not in cofre.Cofre(pessoa.pasta / cofre.ARQUIVO).nomes()


@pytest.mark.skipif(sys.platform != "win32", reason="a proteção é a do Windows")
def test_protecao_do_windows():
    cifra = cofre.cifra_do_sistema()
    fechado = cifra.fechar("ação fictícia".encode())
    assert b"fict" not in fechado and cifra.abrir(fechado).decode() == "ação fictícia"
    with pytest.raises(cofre.CofreInvalido):
        cifra.abrir(b"outra coisa")


@pytest.mark.skipif(sys.platform == "win32", reason="nos outros sistemas não há cofre ainda")
def test_sem_protecao_do_sistema_nao_guarda():
    with pytest.raises(cofre.CofreInvalido, match="gerenciador de senhas"):
        cofre.cifra_do_sistema()
