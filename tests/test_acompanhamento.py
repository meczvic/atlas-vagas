from datetime import date, timedelta

from atlas_vagas.followup import pendentes
from atlas_vagas.painel import gerar
from atlas_vagas.planilha import COLUNAS, escrever_data
from atlas_vagas.relatorio import em_markdown, montar

HOJE = date(2027, 1, 31)


def linha(dias, **dados):
    base = dict.fromkeys(COLUNAS, "")
    dia = escrever_data(HOJE - timedelta(days=dias))
    base |= {"id": "1", "cargo": "Dev", "empresa": "Exemplo", "status": "Enviada"}
    return base | {"enviada_em": dia, "encontrada_em": dia, "nota": "8,0"} | dados


def test_followup_uma_vez_e_so_sem_resposta():
    linhas = [
        linha(6, id="cedo"),
        linha(7, id="hora"),
        linha(10, id="feito", followup_em="25/01/2027"),
        linha(12, id="respondida", status="Entrevista"),
        linha(40, id="velha"),
    ]
    lembretes = pendentes(linhas, HOJE, 7, "Ana")
    assert [x.linha["id"] for x in lembretes] == ["hora", "velha"]
    assert "Exemplo" in lembretes[0].mensagem and lembretes[0].mensagem.endswith("Ana")
    assert lembretes[1].mensagem == ""


def test_semana_conta_pela_data_certa():
    linhas = [linha(0), linha(6), linha(7, resposta_em="30/01/2027", status="Recusada")]
    r = montar(linhas, HOJE)
    assert (r.enviadas, r.respostas, r.total_enviadas, r.aguardando) == (2, 1, 3, 2)


def test_amostra_pequena_nao_vira_conclusao():
    linhas = [linha(20, modalidade="remoto", status="Entrevista", resposta_em="20/01/2027")]
    linhas += [linha(20, modalidade="presencial") for _ in range(8)]
    r = montar(linhas, HOJE)
    assert r.destaques == []
    assert "Ainda não dá para dizer" in em_markdown(r, {})


def test_destaque_mede_avanco_e_nao_recusa():
    recusa = {"status": "Recusada", "resposta_em": "20/01/2027"}
    avanco = {"status": "Entrevista", "resposta_em": "20/01/2027"}
    linhas = [linha(20, modalidade="remoto", **(avanco if i < 2 else {})) for i in range(5)]
    linhas += [linha(20, modalidade="presencial", **recusa) for _ in range(5)]
    assert montar(linhas, HOJE).destaques == [
        "Modalidade: remoto dá mais retorno (2 de 5 avançaram)."
    ]


def test_painel_nao_executa_texto_do_anuncio():
    linhas = [linha(1, cargo="<script>x</script>", link='javascript:alert("1")')]
    linhas.append(linha(1, link='https://x.com/"onclick="y'))
    html = gerar(linhas, montar(linhas, HOJE), HOJE)
    assert "<script" not in html and "javascript:" not in html and '"onclick="' not in html


def test_painel_e_relatorio_vazios():
    r = montar([], HOJE)
    assert "Nenhuma candidatura" in gerar([], r, HOJE)
    assert "0 de 0" in em_markdown(r, {})


def test_encerrar_sem_resposta_para_o_lembrete_e_nao_conta_como_resposta(atlas):
    atlas.vaga()
    assert atlas("marcar", "1", "encerrada")[0] == 2  # ainda não foi enviada
    atlas("marcar", "1", "enviada", "--por-mim")
    codigo, marcada = atlas("marcar", "1", "encerrada")
    assert codigo == 0 and marcada["status"] == "Encerrada" and not marcada["resposta_em"]
    velha = linha(40, status="Encerrada")
    assert pendentes([velha], HOJE, 7, "Ana") == []
    r = montar([velha], HOJE)
    assert (r.total_enviadas, r.total_respostas) == (1, 0)


def test_encerrada_ainda_pode_receber_resposta(atlas):
    atlas.vaga()
    atlas("marcar", "1", "enviada", "--por-mim")
    atlas("marcar", "1", "encerrada")
    codigo, marcada = atlas("marcar", "1", "entrevista")
    assert codigo == 0 and marcada["entrevista_em"]


def test_textos_no_singular_e_sem_genero():
    r = montar([linha(1)], HOJE)
    assert "1 foi enviada há menos de 7 dias" in em_markdown(r, {})
    assert "Obrigad" not in pendentes([linha(8)], HOJE, 7, "Ana")[0].mensagem
