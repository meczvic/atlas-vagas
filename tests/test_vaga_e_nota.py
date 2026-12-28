import dataclasses

import pytest

from atlas_vagas.nota import avaliar
from atlas_vagas.perfil import Perfil, PerfilInvalido, montar
from atlas_vagas.texto import contem, raizes
from atlas_vagas.vaga import Vaga, VagaInvalida, chave, ler_valor, link_limpo


def vaga(**dados):
    return Vaga.de_dict({"titulo": "Analista de Suporte", **dados})


def fator(resultado, nome):
    return next(f for f in resultado.fatores if f.nome == nome)


@pytest.mark.parametrize(
    ("termo", "texto", "ok"),
    [
        ("java", "Vaga JavaScript", False),
        ("JS", "vaga javascript", True),
        ("go", "good vibes, go!", False),
        ("go", "Experiência em Golang", True),
        ("C", "C#", False),
        ("Gestão", "gestao de projetos", True),
        ("node", "Node.js", True),
    ],
)
def test_palavra_inteira(termo, texto, ok):
    assert contem(termo, texto) is ok


def test_genero_e_plural_nao_mudam_o_cargo():
    assert raizes("Desenvolvedora") == raizes("desenvolvedores") == raizes("Desenvolvedor")
    assert raizes("Técnica") == raizes("Técnicos")


@pytest.mark.parametrize(
    ("bruto", "valor"),
    [
        (3500, 3500),
        ("R$ 3.500,00", 3500),
        ("3.500", 3500),
        ("3,5 mil", 3500),
        ("4k", 4000),
        ("1.234.567,89", 1234567.89),
        ("", None),
    ],
)
def test_salario(bruto, valor):
    assert ler_valor(bruto) == valor


def test_link_e_chave_reconhecem_a_mesma_vaga():
    a = "https://www.Exemplo.gupy.io/job/1/?utm_source=x&jobBoardSource=gupy#topo"
    assert link_limpo(a) == "https://exemplo.gupy.io/job/1"
    assert link_limpo("https://x.com/v?id=1") != link_limpo("https://x.com/v?id=2")
    assert chave("ACME S.A.", "Dev Python", "Campinas, SP") == chave(
        "acme s a", "dev  python", "Campinas - São Paulo"
    )


@pytest.mark.parametrize(
    ("descricao", "modalidade"),
    [
        ("Trabalho 100% remoto", "remoto"),
        ("Prestar suporte remoto e presencial aos clientes", ""),
        ("Fazer acesso remoto. Vaga presencial.", "presencial"),
        ("Remoto ou híbrido", ""),
        ("Benefícios: auxílio home office de R$ 190", ""),
        ("Ajuda de custo para home office. Vaga presencial.", "presencial"),
    ],
)
def test_modalidade_so_quando_e_segura(descricao, modalidade):
    assert vaga(descricao=descricao).modalidade == modalidade


def test_remoto_no_titulo_fala_da_vaga():
    assert Vaga.de_dict({"titulo": "Analista de Suporte Remoto"}).modalidade == "remoto"


def test_senioridade_vem_do_titulo():
    assert vaga(descricao="Vai apoiar analistas juniores").senioridade == ""
    assert Vaga.de_dict({"titulo": "Dev Sr."}).senioridade == "senior"


@pytest.mark.parametrize(
    "dados",
    [
        {},
        {"titulo": " "},
        {"titulo": "x", "salrio": 1},
        {"titulo": "x", "requisitos": 3},
        {"titulo": "x", "salario_max": True},
        {"titulo": "x", "empresa_tem_site": "não"},
    ],
)
def test_vaga_invalida_tem_mensagem(dados):
    with pytest.raises(VagaInvalida):
        Vaga.de_dict(dados)


def test_vaga_perfeita_tira_dez(perfil):
    r = avaliar(
        vaga(
            titulo="Analista de Suporte Pleno",
            modalidade="remoto",
            contrato="clt",
            salario_max=4000,
            requisitos=["Conhecimento em Windows", "SQL"],
        ),
        perfil,
    )
    assert (r.nota, r.confianca, r.decisao) == (10.0, "alta", "revisar")


def test_vaga_sem_informacao_fica_no_meio_e_com_confianca_baixa(perfil):
    r = avaliar(Vaga.de_dict({"titulo": "Cozinheiro"}), perfil)
    assert r.nota < 5
    assert r.confianca == "baixa"


def test_lacuna_e_dita_e_nao_disfarcada(perfil):
    r = avaliar(vaga(requisitos=["Python", "Java", "Docker"], desejaveis=["SQL"]), perfil)
    assert r.lacunas == ["Java", "Docker (aprendendo)"]
    assert fator(r, "habilidades").valor == pytest.approx(0.8 * 0.5 + 0.2)


def test_quem_nao_tem_metade_do_obrigatorio_nao_passa_do_corte(perfil):
    dados = {"modalidade": "remoto", "senioridade": "pleno", "contrato": "clt", "salario_max": 4000}
    falta_muito = avaliar(vaga(**dados, requisitos=["Windows", "SAP", "ABAP"]), perfil)
    assert falta_muito.nota == 5.0
    assert falta_muito.decisao == "abaixo do corte"
    assert "Nota limitada a 5,0" in fator(falta_muito, "habilidades").explicacao

    metade = avaliar(vaga(**dados, requisitos=["Windows", "SAP"]), perfil)
    assert metade.nota > 5.0


def test_perfil_grande_nao_e_punido(perfil):
    grande = dataclasses.replace(perfil, tenho=[f"ferramenta{i}" for i in range(40)])
    r = avaliar(vaga(descricao=" ".join(grande.tenho[:5])), grande)
    assert fator(r, "habilidades").valor == 1


def test_piso_depende_do_contrato(perfil):
    clt = avaliar(vaga(contrato="clt", salario_max=4000), perfil)
    pj = avaliar(vaga(contrato="pj", salario_max=4000), perfil)
    assert fator(clt, "salario").valor == 1
    assert fator(pj, "salario").valor == pytest.approx(1 / 3)


def test_pesos_da_pessoa_mudam_a_nota(perfil):
    v = vaga(modalidade="presencial", requisitos=["Python"])
    so_modalidade = dataclasses.replace(
        perfil, pesos={k: 0 for k in perfil.pesos} | {"modalidade": 1}
    )
    assert avaliar(v, so_modalidade).nota == 0
    assert avaliar(v, perfil).nota > 5


@pytest.mark.parametrize(
    "dados",
    [
        {"titulo": "Executivo de Vendas"},
        {"empresa": "firma ruim"},
        {"contrato": "pj"},
        {"eliminatorios_nao_atendidos": ["CNH D"]},
    ],
)
def test_descarte_explica_o_motivo(perfil, dados):
    r = avaliar(vaga(**dados), perfil)
    assert r.decisao == "descartar" and r.motivos_descarte


def test_empresa_bloqueada_e_o_nome_inteiro(perfil):
    assert avaliar(vaga(empresa="Outra Firma Ruim Demais"), perfil).decisao != "descartar"


@pytest.mark.parametrize(
    ("dados", "trecho"),
    [
        ({"nota": {"corte": 11}}, "corte"),
        ({"nota": {"pesos": {"sorte": 3}}}, "sorte"),
        ({"nota": {"pesos": {k: 0 for k in montar({}).pesos}}}, "peso"),
        ({"pretensao": {"clt": "3.500"}}, "clt"),
        ({"busca": {"modalidades": ["lua"]}}, "lua"),
        ({"busca": {"cargos": "Analista"}}, "lista"),
        ({"curriculos": [{"nome": "a"}]}, "arquivo"),
        ({"buscas": {}}, "buscas"),
        ({"envio": {"limite_por_dia": 0}}, "limite_por_dia"),
    ],
)
def test_erro_no_perfil_diz_onde(dados, trecho):
    with pytest.raises(PerfilInvalido, match=trecho):
        montar(dados)


def test_perfil_em_branco_diz_tudo_que_falta():
    assert len(Perfil().faltando()) == 9


def test_explicacoes_em_portugues_correto(perfil):
    r = avaliar(vaga(modalidade="hibrido", senioridade="senior", descricao="Venha."), perfil)
    assert fator(r, "modalidade").explicacao == "Vaga híbrida: você aceita."
    assert fator(r, "senioridade").explicacao == "Vaga sênior, a 1 nível do seu."
    assert fator(r, "habilidades").explicacao == "O anúncio não cita nenhuma habilidade sua."
    r = avaliar(vaga(senioridade="especialista", requisitos=["Python"]), perfil)
    assert "2 níveis" in fator(r, "senioridade").explicacao
    assert fator(r, "habilidades").explicacao == "Atende 1 de 1 obrigatórios."


@pytest.mark.parametrize("texto", ["a combinar", "Não especificado", "Faixa salarial a combinar"])
def test_salario_sem_numero_e_dado_ausente(texto):
    assert ler_valor(texto) is None


def test_link_da_gupy_ignora_de_onde_a_pessoa_veio():
    # O endereço traz {"jobId":123,"source":"..."} codificado; só o número identifica a vaga.
    portal = "https://exemplo.gupy.io/job/eyJqb2JJZCI6MTIzLCJzb3VyY2UiOiJndXB5X3BvcnRhbCJ9"
    outro = "https://exemplo.gupy.io/job/eyJqb2JJZCI6MTIzLCJzb3VyY2UiOiJvdXRybyJ9?jobBoardSource=x"
    assert link_limpo(portal) == link_limpo(outro) == link_limpo("https://exemplo.gupy.io/jobs/123")
    assert link_limpo("https://exemplo.gupy.io/job/nao-e-codigo").endswith("/job/nao-e-codigo")


def test_lacunas_separadas_e_com_o_que_esta_aprendendo(perfil):
    r = avaliar(vaga(requisitos=["Redes: VPN, DNS", "Docker"]), perfil)
    assert "Falta: Redes: VPN, DNS; Docker (aprendendo)." in fator(r, "habilidades").explicacao
