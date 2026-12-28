import pytest

from atlas_vagas.golpe import verificar
from atlas_vagas.vaga import Vaga


def nivel(descricao="", **dados):
    base = {"titulo": "Auxiliar", "empresa": "Empresa Exemplo", "descricao": descricao}
    return verificar(Vaga.de_dict(base | dados))


@pytest.mark.parametrize(
    "texto",
    [
        "Para garantir a vaga, pague a taxa de inscrição de R$ 50.",
        "Faça o pagamento via Pix para liberar o exame.",
        "Você precisa apenas pagar o exame admissional.",
        "Avalie hotéis pelo celular e ganhe comissão. Contratação sem entrevista. Mande seu RG.",
        "O candidato deve comprar o kit de trabalho.",
        "Envie seu CPF e RG. Contato somente pelo WhatsApp.",
        "Informe seus dados bancários e a senha do aplicativo.",
        "Ganhe R$ 300 por dia curtindo. Envie seu CPF.",
    ],
)
def test_golpes_conhecidos(texto):
    v = nivel(texto)
    assert v.nivel == "suspeita" and v.motivos


@pytest.mark.parametrize(
    "texto",
    [
        "Não cobramos taxa de inscrição em nenhuma etapa.",
        "Nunca pedimos que você faça pagamento via Pix. Desconfie de quem pede taxa de cadastro.",
        "Atuar com pagamentos via boleto no financeiro e acompanhar a taxa de conversão.",
        "Conferir documentos e organizar o arquivo. Salário pago todo dia 5.",
        "Pagar boletos, comprar material de escritório e enviar dados bancários ao financeiro.",
        "Enviar cópia do CPF dos clientes ao cartório. Avaliar produtos em teste.",
        "O candidato deve ter experiência em compras.",
        "Benefícios: vale-transporte, curso de inglês e plano de saúde.",
    ],
)
def test_anuncio_serio_nao_e_marcado(texto):
    assert nivel(texto).nivel == "ok", nivel(texto).motivos


def test_negacao_de_uma_frase_nao_protege_a_seguinte():
    assert nivel("Não exigimos experiência. Pague a taxa de cadastro.").nivel == "suspeita"


@pytest.mark.parametrize(
    ("dados", "esperado"),
    [
        ({"contato_email": "rh.vagas@" + "gmail.com"}, "atencao"),
        ({"contato_email": "rh@exemplo.com.br"}, "ok"),
        ({"empresa_tem_site": False}, "atencao"),
        ({"empresa_tem_site": False, "contato_email": "rh@" + "hotmail.com"}, "suspeita"),
        ({"empresa": "Confidencial"}, "atencao"),
        ({"link": "https://bit.ly/x"}, "atencao"),
        ({"link": "https://xn--gup-hoa.io/x"}, "suspeita"),
    ],
)
def test_sinais_fora_do_texto(dados, esperado):
    assert nivel(**dados).nivel == esperado
