"""Painel em um único arquivo HTML: abre com dois cliques, sem internet e sem script."""

from datetime import date
from html import escape

from atlas_vagas.planilha import (
    APROVADA,
    ENVIADA,
    PENDENTE,
    REVISAO,
    Linha,
    escrever_data,
    ler_data,
)
from atlas_vagas.relatorio import Relatorio

_CSS = """
:root{--fundo:#f4f6f3;--papel:#fff;--tinta:#17211b;--suave:#5b685f;--linha:#d8dfd9;--cor:#12664a;
--trilho:#e3ebe5;--aviso:#8a4b08;--aviso-fundo:#fdf0dc}
@media(prefers-color-scheme:dark){:root{--fundo:#111713;--papel:#19211c;--tinta:#e8eee9;
--suave:#9daba1;--linha:#2d3831;--cor:#5cc79d;--trilho:#26312a;--aviso:#f2bd74;--aviso-fundo:#35270f}}
*{box-sizing:border-box}body{margin:0;background:var(--fundo);color:var(--tinta);
font:16px/1.5 system-ui,"Segoe UI",sans-serif}main{max-width:1040px;margin:auto;padding:32px 20px 64px}
h1{font-size:1.75rem;line-height:1.2;margin:0}h2{font-size:1.1rem;margin:40px 0 12px}
.sub{color:var(--suave);margin:4px 0 0}
.funil{list-style:none;margin:28px 0 0;padding:20px;background:var(--papel);border:1px solid var(--linha);
border-radius:10px;display:grid;gap:12px}
.funil li{display:grid;grid-template-columns:9.5rem 1fr 3rem;gap:12px;align-items:center}
.funil b{font-variant-numeric:tabular-nums;text-align:right;font-size:1.15rem}
.trilho{height:18px;background:var(--trilho);border-radius:4px;overflow:hidden}
.trilho i{display:block;height:100%;background:var(--cor)}
.rolar{overflow-x:auto;background:var(--papel);border:1px solid var(--linha);border-radius:10px}
table{border-collapse:collapse;width:100%;min-width:620px}
th,td{text-align:left;padding:10px 14px;border-bottom:1px solid var(--linha);vertical-align:top}
tr:last-child td{border-bottom:0}th{font-size:.85rem;color:var(--suave);font-weight:600}
td.n{font-variant-numeric:tabular-nums;font-weight:600}small{color:var(--suave);display:block}
.alerta{color:var(--aviso);background:var(--aviso-fundo);border-radius:4px;padding:1px 6px;
display:inline-block;font-size:.85rem;margin-top:4px}
a{color:var(--cor)}a:focus-visible{outline:2px solid var(--cor);outline-offset:2px}
.vazio{padding:20px;color:var(--suave);margin:0}
@media(max-width:560px){.funil li{grid-template-columns:7rem 1fr 2.2rem}}
"""


def gerar(linhas: list[Linha], r: Relatorio, hoje: date) -> str:
    entrevistas = sum(1 for x in linhas if x["entrevista_em"])
    etapas = [
        ("Encontradas", len(linhas)),
        ("Aprovadas", sum(1 for x in linhas if x["aprovada_em"] or x["enviada_em"])),
        ("Enviadas", r.total_enviadas),
        ("Com resposta", r.total_respostas),
        ("Entrevistas", entrevistas),
    ]
    maior = max(1, etapas[0][1])
    funil = "".join(
        f'<li><span>{nome}</span><span class="trilho"><i style="width:{100 * n / maior:.1f}%"></i>'
        f"</span><b>{n}</b></li>"
        for nome, n in etapas
    )
    espera = sorted(
        (x for x in linhas if x["status"] in (REVISAO, APROVADA, PENDENTE)),
        key=lambda x: -_nota(x),
    )
    andamento = sorted(
        (x for x in linhas if x["enviada_em"]),
        key=lambda x: ler_data(x["enviada_em"]) or date.min,
        reverse=True,
    )
    aguardando = sum(1 for x in andamento if x["status"] == ENVIADA)
    destaques = "".join(f"<li>{escape(d)}</li>" for d in r.destaques)
    aprendizado = f"<h2>O que dá mais retorno</h2><ul>{destaques}</ul>" if destaques else ""
    return (
        '<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
        "style-src 'unsafe-inline'\">"
        f"<title>Minhas candidaturas</title><style>{_CSS}</style></head><body><main>"
        "<h1>Minhas candidaturas</h1>"
        f'<p class="sub">Atualizado em {escrever_data(hoje)}. Nos últimos 7 dias: {r.enviadas} '
        f"enviadas e {r.respostas} respostas.</p>"
        f'<ul class="funil">{funil}</ul>'
        f"<h2>Esperando você ({len(espera)})</h2>{_tabela(espera, 'Nada esperando sua decisão.')}"
        f"<h2>Enviadas ({len(andamento)}, {aguardando} sem resposta)</h2>"
        f"{_tabela(andamento, 'Nenhuma candidatura enviada ainda.', enviadas=True)}"
        f"{aprendizado}</main></body></html>\n"
    )


def _tabela(linhas: list[Linha], vazio: str, *, enviadas: bool = False) -> str:
    if not linhas:
        return f'<div class="rolar"><p class="vazio">{vazio}</p></div>'
    ultima = "Enviada em" if enviadas else "Falta"
    corpo = "".join(
        f'<tr><td class="n">{escape(x["nota"])}</td><td>{_link(x)}<small>{escape(x["empresa"])}'
        f"</small>{_alerta(x)}</td><td>{escape(x['modalidade'] or x['local'])}</td>"
        f"<td>{escape(x['status'])}</td>"
        f"<td>{escape(x['enviada_em'] if enviadas else x['motivo'] or x['falta'])}</td></tr>"
        for x in linhas
    )
    return (
        '<div class="rolar"><table><thead><tr><th>Nota</th><th>Vaga</th><th>Onde</th>'
        f"<th>Situação</th><th>{ultima}</th></tr></thead><tbody>{corpo}</tbody></table></div>"
    )


def _link(x: Linha) -> str:
    cargo = escape(x["cargo"])
    if not x["link"].lower().startswith(("https://", "http://")):
        return cargo
    return f'<a href="{escape(x["link"], quote=True)}" rel="noreferrer noopener">{cargo}</a>'


def _alerta(x: Linha) -> str:
    return f'<span class="alerta">{escape(x["alerta"])}</span>' if x["alerta"] else ""


def _nota(x: Linha) -> float:
    try:
        return float(x["nota"].replace(",", "."))
    except ValueError:
        return 0.0
