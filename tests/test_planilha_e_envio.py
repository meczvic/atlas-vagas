"""O porteiro: nada é enviado sem aprovação e nada é reenviado às cegas."""

from datetime import date

import pytest

from atlas_vagas.planilha import ErroPlanilha, Planilha, escrever_data, ler_data


def test_fluxo_completo(atlas):
    v = atlas.vaga()
    assert v["status"] == "Em revisão" and v["quem_envia"] == "agente"
    codigo, erro = atlas("enviar", v["id"])
    assert codigo == 2 and "não foi aprovada" in erro["erro"]
    assert atlas("aprovar", v["id"])[0] == 0
    assert atlas("enviar", v["id"])[1]["liberado"] is True
    codigo, erro = atlas("enviar", v["id"])
    assert codigo == 2 and "sem confirmação" in erro["erro"]
    assert atlas("marcar", v["id"], "enviada")[1]["enviada_em"] == escrever_data(date.today())
    assert atlas("enviar", v["id"])[0] == 2
    assert atlas("marcar", v["id"], "entrevista")[1]["entrevista_em"]


def test_queda_no_meio_exige_conferencia_da_pessoa(atlas):
    i = atlas.vaga()["id"]
    atlas("aprovar", i)
    atlas("enviar", i)
    assert atlas("aprovar", i)[0] == 2
    assert atlas("reabrir", i)[1]["status"] == "Aprovada"
    assert atlas("enviar", i)[0] == 0


def test_marcar_nao_pula_o_porteiro(atlas):
    i = atlas.vaga()["id"]
    assert atlas("marcar", i, "enviada")[0] == 2
    assert atlas("marcar", i, "aprovada")[0] == 2
    assert atlas("marcar", i, "entrevista")[0] == 2
    assert atlas("marcar", i, "enviada", "--por-mim")[0] == 0


@pytest.mark.parametrize(
    ("link", "trecho"),
    [
        ("https://br.indeed.com/viewjob?jk=1", "proíbem"),
        ("https://www.linkedin.com/jobs/view/1", "fora"),
        ("https://carreiras.exemplo.com/1", "clica"),
        ("https://gupy.io.golpe.com/1", "clica"),
        ("", "clica"),
    ],
)
def test_politica_vem_do_endereco_real(atlas, link, trecho):
    i = atlas.vaga(link=link, site="Gupy")["id"]
    atlas("aprovar", i)
    codigo, erro = atlas("enviar", i)
    assert codigo == 2 and trecho in erro["erro"]


def test_limite_diario_conta_tentativas(atlas):
    ids = [
        atlas.vaga(titulo=f"Analista de Suporte {i}", link=f"https://a.gupy.io/jobs/{i}")["id"]
        for i in range(3)
    ]
    atlas("aprovar", *ids)
    assert [atlas("enviar", i)[0] for i in ids] == [0, 0, 2]


def test_suspeita_de_golpe_pede_segunda_confirmacao(atlas):
    i = atlas.vaga(descricao="Pague a taxa de cadastro.")["id"]
    assert atlas("aprovar", i)[0] == 2
    assert atlas("aprovar", i, "--mesmo-suspeita")[0] == 0


def test_aprovacao_em_lote_e_tudo_ou_nada(atlas):
    i = atlas.vaga()["id"]
    assert atlas("aprovar", i, "99")[0] == 2
    assert atlas("lista")[1][0]["status"] == "Em revisão"


def test_repetida_nao_vira_linha_nova(atlas):
    i = atlas.vaga()["id"]
    outra = atlas.vaga(link="https://exemplo.gupy.io/jobs/1?utm_source=x")
    outro_site = atlas.vaga(link="https://www.catho.com.br/vagas/x/9")
    assert outra["repetida"]["id"] == outro_site["repetida"]["id"] == i
    assert len(atlas("lista")[1]) == 1


def test_abaixo_do_corte_sai_da_fila_mas_pode_ser_aprovada(atlas):
    v = atlas.vaga(titulo="Cozinheiro", modalidade="presencial", requisitos=["Forno"])
    assert v["status"] == "Pulada"
    assert atlas("aprovar", v["id"])[0] == 0


def test_excel_preserva_coluna_da_pessoa_e_neutraliza_formula(tmp_path):
    arquivo = tmp_path / "planilha.csv"
    p = Planilha.abrir(arquivo)
    p.registrar({"cargo": '=HYPERLINK("http://x")', "empresa": "Pão; Cia\nLtda"}, date.today())
    p.salvar()
    bruto = arquivo.read_bytes()
    assert bruto.startswith(b"\xef\xbb\xbf") and b"'=HYPERLINK" in bruto
    texto = bruto.decode("utf-8-sig").splitlines()
    texto = [texto[0] + ";minha nota", texto[1] + ";gostei"]
    arquivo.write_bytes("\r\n".join(texto).encode("cp1252"))  # Excel salvou em ANSI
    p = Planilha.abrir(arquivo)
    assert p.linhas[0]["cargo"].startswith("=HYPER") and p.linhas[0]["empresa"] == "Pão; Cia Ltda"
    p.salvar()
    assert Planilha.abrir(arquivo).linhas[0]["minha nota"] == "gostei"


def test_planilha_quebrada_avisa(tmp_path):
    arquivo = tmp_path / "planilha.csv"
    arquivo.write_text("a;b\n1;2\n", encoding="utf-8")
    with pytest.raises(ErroPlanilha, match="colunas"):
        Planilha.abrir(arquivo)
    arquivo.write_text("id;status\n1;Enviada\n1;Pulada\n", encoding="utf-8")
    with pytest.raises(ErroPlanilha, match="mesmo id"):
        Planilha.abrir(arquivo)


def test_datas():
    assert ler_data("05/01/2027") == ler_data("2027-01-05") == date(2027, 1, 5)
    assert ler_data("ontem") is None


def test_planilha_mostra_palavras_acentuadas(atlas):
    atlas.vaga(modalidade="hibrido", salario_max=None, contrato="clt", empresa="Confidencial")
    linha = atlas("lista")[1][0]
    assert (linha["modalidade"], linha["contrato"]) == ("híbrido", "CLT")
    assert "confirmar salário" in linha["falta"]
    assert linha["alerta"].startswith("atenção: ")


def test_empresas_ocultas_nao_viram_a_mesma_vaga(atlas):
    for i in (1, 2):
        nova = atlas.vaga(empresa="Confidencial", link=f"https://www.vagas.com.br/vagas/v{i}/dev")
        assert nova["id"] == str(i) and not nova["repetida"]
    assert atlas.vaga(empresa="Confidencial", link="https://www.vagas.com.br/vagas/v2/dev")[
        "repetida"
    ]


def test_responder_usa_a_pretensao_do_contrato_da_vaga(atlas):
    perfil = atlas.pasta / "perfil.toml"
    texto = perfil.read_text("utf-8").replace("minimo = 3000", "minimo = 3000\npj = 5000")
    perfil.write_text(texto, encoding="utf-8")
    pj = atlas.vaga(contrato="pj")
    codigo, saida = atlas("responder", "Qual sua pretensão salarial?", "--id", pj["id"])
    assert codigo == 0 and saida["texto"] == "R$ 5.000,00 por mês (PJ)."
    assert atlas("responder", "Pretensão salarial")[1]["texto"] == "R$ 3.000,00 por mês."
