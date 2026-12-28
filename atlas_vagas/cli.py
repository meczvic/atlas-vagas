"""Linha de comando usada pelo Claude (com --json) e pela pessoa (texto)."""

import argparse
import getpass
import json
import sys
from dataclasses import asdict
from datetime import date
from pathlib import Path
from typing import Any

from atlas_vagas import __version__ as versao
from atlas_vagas import (
    area_de_transferencia,
    cadastro,
    cofre,
    curriculo,
    followup,
    golpe,
    nota,
    painel,
    pasta,
    perfil,
    planilha,
    relatorio,
    respostas,
    sites,
    vaga,
)

ERROS = (
    perfil.PerfilInvalido, planilha.ErroPlanilha, pasta.PastaInsegura, respostas.BancoInvalido,
    sites.SiteInvalido, vaga.VagaInvalida, cadastro.CadastroInvalido, cadastro.PaginaRecusada,
    cofre.CofreInvalido,
)  # fmt: skip


class App:
    def __init__(self, args: argparse.Namespace) -> None:
        self.args = args
        self.pasta = pasta.localizar(args.pasta)
        self.hoje = date.today()

    def perfil(self) -> perfil.Perfil:
        return perfil.carregar(self.pasta / "perfil.toml")

    def planilha(self) -> planilha.Planilha:
        pasta.exigir_segura(self.pasta)
        return planilha.Planilha.abrir(self.pasta / "planilha.csv")

    def sites(self) -> list[sites.Site]:
        return sites.carregar(self.pasta / "sites")

    def cofre(self) -> cofre.Cofre:
        return cofre.Cofre(self.pasta / cofre.ARQUIVO)

    def dizer(self, dados: Any, texto: str) -> None:
        if self.args.json:
            print(json.dumps(dados, ensure_ascii=False, indent=2, default=str))
        else:
            print(texto)

    # --- começo -----------------------------------------------------------

    def iniciar(self) -> int:
        novos = pasta.criar(self.pasta)
        texto = f"Pasta pronta em {self.pasta}\n"
        texto += (
            "\n".join(f"  criei {p.name}" for p in novos)
            if novos
            else "  você já tinha os arquivos; não mudei nada"
        )
        self.dizer({"pasta": self.pasta, "criados": [p.name for p in novos]}, texto)
        return 0

    def checar(self) -> int:
        p = self.perfil()
        problemas = []
        for c in p.curriculos:
            if not self._arquivo(c.arquivo).is_file():
                problemas.append(f"não achei o currículo {c.nome!r}: {self._arquivo(c.arquivo)}")
        lista = self.sites()
        conhecidos = {s.id for s in lista}
        problemas += [f"não conheço o site {s!r}" for s in p.sites if s not in conhecidos]
        banco = respostas.carregar(self.pasta / "respostas.toml")
        prontas = sum(1 for r in banco if r.texto)
        abas = self.planilha()
        faltando = p.faltando()
        dados = {
            "pasta": self.pasta,
            "pronto": not faltando and not problemas,
            "faltando": faltando,
            "problemas": problemas,
            "respostas_prontas": prontas,
            "respostas_total": len(banco),
            "cadastro": self.cofre().nomes(),
            "vagas_na_planilha": len(abas.linhas),
            "corte": p.corte,
            "limite_por_dia": p.limite_por_dia,
            "sites": p.sites or sorted(conhecidos),
        }
        texto = [f"Pasta: {self.pasta}"]
        texto += [f"  falta: {f}" for f in faltando] + [f"  problema: {x}" for x in problemas]
        if dados["pronto"]:
            texto.append("Tudo certo para buscar vagas.")
        texto.append(f"Respostas prontas: {prontas} de {len(banco)}")
        self.dizer(dados, "\n".join(texto))
        return 0 if dados["pronto"] else 1

    def _arquivo(self, nome: str) -> Path:
        caminho = Path(nome).expanduser()
        return caminho if caminho.is_absolute() else self.pasta / "curriculos" / caminho

    # --- avaliar e revisar --------------------------------------------------

    def avaliar(self) -> int:
        p, plan, lista_sites = self.perfil(), self.planilha(), self.sites()
        bruto = _ler_json(self.args.arquivo)
        vagas = [vaga.Vaga.de_dict(v) for v in (bruto if isinstance(bruto, list) else [bruto])]
        saida = []
        for v in vagas:
            repetida = plan.duplicada(
                link=v.link, empresa=v.empresa, titulo=v.titulo, local=v.local
            )
            r, g, c = nota.avaliar(v, p), golpe.verificar(v), curriculo.escolher(v, p)
            site = sites.do_link(v.link, lista_sites)
            item: dict[str, Any] = {
                "titulo": v.titulo,
                "empresa": v.empresa,
                "nota": r.nota,
                "confianca": r.confianca,
                "decisao": r.decisao,
                "motivos_descarte": r.motivos_descarte,
                "fatores": [asdict(f) for f in r.fatores],
                "lacunas": r.lacunas,
                "golpe": {"nivel": g.nivel, "motivos": g.motivos},
                "curriculo": {"nome": c.curriculo.nome, "motivo": c.motivo} if c else None,
                "quem_envia": sites.politica(v.link, lista_sites),
                "repetida": repetida and {"id": repetida["id"], "status": repetida["status"]},
                "id": repetida["id"] if repetida else None,
            }
            if self.args.registrar and not repetida:
                linha = plan.registrar(_linha(v, r, g, c, site, p), self.hoje)
                item["id"], item["status"] = linha["id"], linha["status"]
            saida.append(item)
        if self.args.registrar:
            plan.salvar()
        saida.sort(key=lambda x: (x["decisao"] != "revisar", -x["nota"]))
        self.dizer(saida, "\n\n".join(_texto_avaliacao(x) for x in saida))
        return 0

    def lista(self) -> int:
        linhas = self.planilha().linhas
        if self.args.status:
            alvo = planilha.ler_status(self.args.status)
            linhas = [x for x in linhas if x["status"] == alvo]
        linhas = sorted(linhas, key=lambda x: -_decimal(x["nota"]))
        texto = "\n".join(_texto_linha(x) for x in linhas) or "Nenhuma vaga aqui."
        self.dizer(linhas, texto)
        return 0

    def aprovar(self) -> int:
        plan = self.planilha()
        feitas = [
            plan.aprovar(i, self.hoje, mesmo_suspeita=self.args.mesmo_suspeita)
            for i in self.args.ids
        ]
        plan.salvar()
        self.dizer(feitas, "\n".join(f"Aprovada: {_texto_linha(x)}" for x in feitas))
        return 0

    def pular(self) -> int:
        _sem_documento(self.args.motivo)
        plan = self.planilha()
        feitas = [
            plan.marcar(i, planilha.PULADA, self.hoje, motivo=self.args.motivo)
            for i in self.args.ids
        ]
        plan.salvar()
        self.dizer(feitas, "\n".join(f"Pulada: {_texto_linha(x)}" for x in feitas))
        return 0

    # --- envio ----------------------------------------------------------------

    def enviar(self) -> int:
        plan, p = self.planilha(), self.perfil()
        politica = sites.politica(plan.achar(self.args.id)["link"], self.sites())
        linha = plan.iniciar_envio(self.args.id, self.hoje, p.limite_por_dia, politica)
        plan.salvar()
        self.dizer(
            {"liberado": True, "vaga": linha},
            f"Liberado: {linha['cargo']} ({linha['empresa']}). Envie agora e, só com a confirmação "
            f"do site na tela, rode: marcar {linha['id']} enviada",
        )
        return 0

    def marcar(self) -> int:
        _sem_documento(self.args.motivo)
        plan = self.planilha()
        linha = plan.marcar(
            self.args.id,
            planilha.ler_status(self.args.status),
            self.hoje,
            por_mim=self.args.por_mim,
            motivo=self.args.motivo,
        )
        plan.salvar()
        self.dizer(linha, _texto_linha(linha))
        return 0

    def reabrir(self) -> int:
        plan = self.planilha()
        linha = plan.reabrir(self.args.id)
        plan.salvar()
        self.dizer(linha, f"Liberada para tentar de novo: {_texto_linha(linha)}")
        return 0

    # --- respostas ----------------------------------------------------------------

    def responder(self) -> int:
        p, contrato = self.perfil(), ""
        valores = {"nome": p.nome}
        if self.args.id:
            linha = self.planilha().achar(self.args.id)
            valores |= {"empresa": linha["empresa"], "cargo": linha["cargo"]}
            contrato = linha["contrato"]
        banco = respostas.carregar(self.pasta / "respostas.toml")
        achado = respostas.buscar(
            self.args.pergunta,
            banco,
            valores,
            pretensao=p.piso(vaga.canonico_contrato(contrato)),
            contrato=contrato,
        )
        self.dizer(asdict(achado), achado.texto or f"[{achado.tipo}] {achado.orientacao}")
        return 0

    def guardar(self) -> int:
        dados = _ler_json(self.args.arquivo)
        if not isinstance(dados, dict):
            raise respostas.BancoInvalido('Use {"pergunta": "...", "texto": "..."}.')
        pergunta, texto = str(dados.get("pergunta", "")), str(dados.get("texto", ""))
        respostas.adicionar(self.pasta / "respostas.toml", pergunta, texto)
        self.dizer({"guardada": pergunta}, f"Guardei a resposta para: {pergunta}")
        return 0

    # --- cadastro protegido ----------------------------------------------------------

    def campos(self) -> int:
        """Para o agente: valores de cadastro prontos para a página. Documento nunca sai aqui."""
        linha, p = self.planilha().achar(self.args.id), self.perfil()
        aprovada = linha["status"] in (planilha.APROVADA, planilha.PENDENTE)
        if not aprovada or not linha["aprovada_em"]:
            raise planilha.ErroPlanilha(f"Vaga {linha['id']} ainda não foi aprovada pela pessoa.")
        host = cadastro.conferir_pagina(self.args.pagina, self.sites(), p.dominios_confiaveis)
        do_perfil, guardado = _do_perfil(p), self.cofre()
        pedidos = _ler_json(self.args.arquivo)
        dados = cadastro.preencher(
            pedidos,
            lambda campo: do_perfil.get(campo) or guardado.ler(campo),
            {**dict.fromkeys(guardado.nomes()), **do_perfil},
        )
        if self.args.conferir:
            dados = cadastro.conferir(pedidos, dados)
        texto = "\n".join(f"{x['rotulo']}: {x['situacao']}" for x in dados["campos"])
        self.dizer({"site": host, **dados}, f"{host}\n{texto}\n{dados['motivo']}".strip())
        return 0

    def guardar_cadastro(self) -> int:
        dados = _ler_json(self.args.arquivo)
        if not isinstance(dados, dict) or not dados:
            raise cadastro.CadastroInvalido('Use {"cep": "...", "bairro": "..."}.')
        if any(c in cadastro.DOCUMENTOS for c in dados):
            raise cadastro.CadastroInvalido("CPF e RG só a pessoa guarda, com `cadastro`.")
        for campo, valor in dados.items():  # confere tudo antes de gravar qualquer um
            cadastro.limpar(campo, str(valor))
        guardado = self.cofre()
        for campo, valor in dados.items():
            guardado.guardar(campo, str(valor))
        self.dizer({"guardados": list(dados)}, f"Guardei: {', '.join(dados)}")
        return 0

    def cadastro(self) -> int:
        guardado = self.cofre()
        if self.args.apagar:
            guardado.apagar(self.args.apagar)
            print(f"Apaguei: {cadastro.CAMPOS[self.args.apagar]}")
            return 0
        _exigir_pessoa()
        print("Fica cifrado neste computador. O que você digita não aparece. Enter pula.\n")
        ja, do_perfil = guardado.nomes(), _do_perfil(self.perfil())
        for campo, nome in cadastro.CAMPOS.items():
            if campo in do_perfil or (self.args.campo and campo != self.args.campo):
                continue
            while True:
                valor = getpass.getpass(f"{nome}{' [já guardado]' if campo in ja else ''}: ")
                if not valor.strip():
                    break
                try:
                    guardado.guardar(campo, valor)
                    break
                except cadastro.CadastroInvalido as erro:
                    print(f"  {erro}")
        nomes = [cadastro.CAMPOS[c] for c in guardado.nomes()]
        print(f"\nNo cofre: {', '.join(nomes) or 'nada ainda'}")
        return 0

    def copiar(self) -> int:
        _exigir_pessoa()
        confiaveis = self.perfil().dominios_confiaveis
        host = cadastro.conferir_pagina(self.args.pagina, self.sites(), confiaveis, pessoa=True)
        campo = self.args.campo
        nome, guardado = cadastro.CAMPOS[campo], self.cofre()
        valor = cadastro.formatar(
            campo, guardado.ler(campo), tipo="number" if self.args.so_numeros else ""
        )
        print(f"Copiar seu {nome} para colar em {host}?")
        if input("[s/N] ").strip().lower() != "s":
            raise cadastro.CadastroInvalido("Nada foi copiado.")
        print(f"Cole agora. Some da área de transferência em {area_de_transferencia.SEGUNDOS} s.")
        area_de_transferencia.copiar_por(valor or "")
        return 0

    # --- acompanhamento -----------------------------------------------------------

    def followup(self) -> int:
        plan, p = self.planilha(), self.perfil()
        if self.args.feito:
            linha = plan.achar(self.args.feito)
            if not linha["enviada_em"]:
                raise planilha.ErroPlanilha(f"Vaga {linha['id']} ainda não foi enviada.")
            linha["followup_em"] = planilha.escrever_data(self.hoje)
            plan.salvar()
            self.dizer(linha, f"Anotei o contato: {_texto_linha(linha)}")
            return 0
        lembretes = followup.pendentes(plan.linhas, self.hoje, p.dias_followup, p.nome)
        dados = [
            {"id": x.linha["id"], "empresa": x.linha["empresa"], "cargo": x.linha["cargo"],
             "dias": x.dias, "mensagem": x.mensagem, "encerrar": not x.mensagem}
            for x in lembretes
        ]  # fmt: skip
        partes = [
            f"#{x.linha['id']} {x.linha['cargo']} ({x.linha['empresa']}), {x.dias} dias\n"
            + (
                x.mensagem
                or "Mais de 30 dias sem resposta. Para tirar daqui: "
                f"marcar {x.linha['id']} encerrada"
            )
            for x in lembretes
        ]
        self.dizer(dados, "\n\n".join(partes) or "Nenhuma candidatura esperando follow-up.")
        return 0

    def relatorio(self) -> int:
        plan = self.planilha()
        r = relatorio.montar(plan.linhas, self.hoje, self.args.dias)
        self.dizer({**asdict(r), "funil": plan.funil()}, relatorio.em_markdown(r, plan.funil()))
        return 0

    def painel(self) -> int:
        plan = self.planilha()
        r = relatorio.montar(plan.linhas, self.hoje)
        destino = self.pasta / "painel.html"
        destino.write_text(painel.gerar(plan.linhas, r, self.hoje), encoding="utf-8")
        self.dizer({"arquivo": destino}, f"Painel pronto: {destino}")
        return 0

    def listar_sites(self) -> int:
        lista = self.sites()
        dados: list[dict[str, Any]] = [
            {"id": s.id, "nome": s.nome, "envio": s.envio, "login": s.login,
             "conferido_em": s.conferido_em, "motivo": s.motivo, "guia": s.arquivo,
             "busca": s.link_de_busca(self.args.termo) if self.args.termo else s.busca}
            for s in lista
        ]  # fmt: skip
        texto = "\n".join(
            f"{s['nome']} ({s['id']}): {sites.POLITICAS[s['envio']]}"
            + (f"\n  {s['busca']}" if self.args.termo and s["busca"] else "")
            for s in dados
        )
        self.dizer(dados, texto)
        return 0


def _do_perfil(p: perfil.Perfil) -> dict[str, str]:
    """O que o perfil.toml já tem não é pedido de novo no cofre."""
    cidade, _, uf = p.cidade.rpartition(",")
    bruto = {
        "nome": p.nome, "email": p.email, "telefone": p.telefone,
        "cidade": cidade or p.cidade, "estado": uf if cidade else "",
    }  # fmt: skip
    saida = {}
    for campo, valor in bruto.items():
        try:
            saida[campo] = cadastro.limpar(campo, valor)
        except cadastro.CadastroInvalido:
            continue  # vazio ou escrito de outro jeito: conta como ausente
    return saida


def _exigir_pessoa() -> None:
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        raise cadastro.CadastroInvalido("Este comando é da pessoa, no terminal dela.")


def _sem_documento(motivo: str) -> None:
    if cadastro.tem_cpf(motivo):
        raise planilha.ErroPlanilha("Tire o CPF do motivo: documento não entra na planilha.")


def _linha(
    v: vaga.Vaga,
    r: nota.Resultado,
    g: golpe.Verificacao,
    c: curriculo.Escolha | None,
    site: sites.Site | None,
    p: perfil.Perfil,
) -> planilha.Linha:
    if r.decisao == "descartar":
        status, motivo = planilha.PULADA, "; ".join(r.motivos_descarte)
    elif r.decisao == "abaixo do corte":
        status = planilha.PULADA
        motivo = f"nota {_br(r.nota)} abaixo do seu corte {_br(p.corte)}"
    else:
        status, motivo = planilha.REVISAO, ""
    nao_informado = [f.nome for f in r.fatores if f.valor is None]
    falta = [*r.lacunas, *(f"confirmar {vaga.rotulo(n)}" for n in nao_informado)]
    salario = v.salario_max or v.salario_min
    return {
        "status": status,
        "empresa": v.empresa,
        "cargo": v.titulo,
        "nota": _br(r.nota),
        "local": v.local,
        "modalidade": vaga.rotulo(v.modalidade),
        "contrato": vaga.rotulo(v.contrato),
        "senioridade": vaga.rotulo(v.senioridade),
        "salario": f"{salario:.0f}" if salario else "",
        "site": site.nome if site else v.site,
        "link": v.link,
        "curriculo": c.curriculo.nome if c else "",
        "alerta": f"{vaga.rotulo(g.nivel)}: {'; '.join(g.motivos)}" if g.alertas else "",
        "falta": "; ".join(falta),
        "motivo": motivo,
    }


def _texto_avaliacao(x: dict[str, Any]) -> str:
    partes = [
        f"{'#' + x['id'] + ' ' if x['id'] else ''}{x['titulo']} ({x['empresa'] or 'sem empresa'})",
        f"  Nota {_br(x['nota'])}, confiança {vaga.rotulo(x['confianca'])}: {x['decisao']}",
        *(f"  - {vaga.rotulo(f['nome'])}: {f['explicacao']}" for f in x["fatores"]),
        *(f"  - descarte: {m}" for m in x["motivos_descarte"]),
    ]
    if x["golpe"]["motivos"]:
        partes.append(
            f"  Golpe ({vaga.rotulo(x['golpe']['nivel'])}): {'; '.join(x['golpe']['motivos'])}"
        )
    if x["curriculo"]:
        partes.append(f"  Currículo: {x['curriculo']['nome']} ({x['curriculo']['motivo']})")
    if x["repetida"]:
        partes.append(f"  Já está na planilha como {x['repetida']['status']}.")
    return "\n".join(partes)


def _texto_linha(x: planilha.Linha) -> str:
    extra = f" | {x['alerta']}" if x["alerta"] else ""
    motivo = f" | {x['motivo']}" if x["motivo"] else ""
    return f"#{x['id']} [{x['status']}] {x['nota']} {x['cargo']} ({x['empresa']}){motivo}{extra}"


def _br(n: float) -> str:
    return f"{n:.1f}".replace(".", ",")


def _decimal(texto: str) -> float:
    try:
        return float(texto.replace(",", "."))
    except ValueError:
        return 0.0


def _ler_json(origem: str) -> Any:
    try:
        texto = (
            sys.stdin.buffer.read().decode("utf-8-sig")
            if origem == "-"
            else Path(origem).expanduser().read_text(encoding="utf-8-sig")
        )
        return json.loads(texto)
    except FileNotFoundError as erro:
        raise vaga.VagaInvalida(f"Não achei o arquivo {origem}.") from erro
    except (json.JSONDecodeError, UnicodeDecodeError) as erro:
        raise vaga.VagaInvalida(f"{origem} não é um JSON válido em UTF-8: {erro}") from erro


def montar_parser() -> argparse.ArgumentParser:
    comum = argparse.ArgumentParser(add_help=False)
    comum.add_argument("--json", action="store_true", help="saída para o agente")
    comum.add_argument("--pasta", help="pasta dos seus dados (padrão: ~/meu-atlas)")
    raiz = argparse.ArgumentParser(prog="atlas", description="Atlas Vagas: seu agente de vagas.")
    raiz.add_argument("--version", action="version", version=versao)
    sub = raiz.add_subparsers(dest="comando", required=True, metavar="comando")

    def novo(nome: str, funcao: Any, ajuda: str) -> argparse.ArgumentParser:
        p = sub.add_parser(nome, parents=[comum], help=ajuda, description=ajuda)
        p.set_defaults(funcao=funcao)
        return p

    novo("iniciar", App.iniciar, "cria a pasta com o perfil em branco")
    novo("checar", App.checar, "diz o que falta no perfil")
    p = novo("avaliar", App.avaliar, "dá nota, procura golpe e escolhe o currículo")
    p.add_argument("arquivo", help="JSON com uma vaga ou uma lista delas; - lê da entrada")
    p.add_argument("--registrar", action="store_true", help="também anota na planilha")
    p = novo("lista", App.lista, "mostra as vagas da planilha")
    p.add_argument("--status", help="só as que estão nesta situação")
    p = novo("aprovar", App.aprovar, "registra que a pessoa aprovou estas vagas")
    p.add_argument("ids", nargs="+")
    p.add_argument("--mesmo-suspeita", action="store_true", help="a pessoa conferiu o alerta")
    p = novo("pular", App.pular, "tira estas vagas da fila")
    p.add_argument("ids", nargs="+")
    p.add_argument("--motivo", default="a pessoa preferiu pular")
    p = novo("enviar", App.enviar, "confere se o envio está liberado e anota a tentativa")
    p.add_argument("id")
    p = novo("marcar", App.marcar, "muda a situação de uma vaga")
    p.add_argument("id")
    p.add_argument("status")
    p.add_argument("--por-mim", action="store_true", help="a própria pessoa enviou")
    p.add_argument("--motivo", default="")
    p = novo("reabrir", App.reabrir, "a pessoa conferiu que o envio anterior não chegou")
    p.add_argument("id")
    p = novo("responder", App.responder, "procura a resposta no seu banco")
    p.add_argument("pergunta")
    p.add_argument("--id", help="vaga, para trocar {empresa} e {cargo}")
    p = novo("guardar-resposta", App.guardar, "guarda uma resposta que a pessoa aprovou")
    p.add_argument("arquivo", help='JSON {"pergunta": "...", "texto": "..."}; - lê da entrada')
    p = novo("campos", App.campos, "dá os dados de cadastro que a página pede, menos documento")
    p.add_argument("arquivo", help='JSON [{"rotulo": "CEP", "obrigatorio": true}]; - lê da entrada')
    p.add_argument("--id", required=True, help="vaga aprovada")
    p.add_argument("--pagina", required=True, help="endereço que está aberto agora")
    p.add_argument("--conferir", action="store_true", help='compara com o "valor" lido da tela')
    p = novo("guardar-cadastro", App.guardar_cadastro, "guarda dados de cadastro, menos documento")
    p.add_argument("arquivo", help='JSON {"cep": "...", "bairro": "..."}; - lê da entrada')
    p = novo("cadastro", App.cadastro, "você guarda seus dados no cofre, inclusive CPF e RG")
    p.add_argument("--campo", choices=list(cadastro.CAMPOS), help="só este")
    p.add_argument("--apagar", choices=list(cadastro.CAMPOS), help="tira do cofre")
    p = novo("copiar", App.copiar, "você copia CPF ou RG para colar no formulário")
    p.add_argument("campo", choices=cadastro.DOCUMENTOS)
    p.add_argument("--pagina", required=True, help="endereço do formulário")
    p.add_argument("--so-numeros", action="store_true", help="sem ponto nem traço")
    p = novo("followup", App.followup, "mostra quem merece um lembrete")
    p.add_argument("--feito", metavar="ID", help="anota que a mensagem foi enviada")
    p = novo("relatorio", App.relatorio, "resumo da semana")
    p.add_argument("--dias", type=int, default=7, choices=range(1, 366), metavar="N")
    novo("painel", App.painel, "gera o painel.html")
    p = novo("sites", App.listar_sites, "sites disponíveis e quem envia em cada um")
    p.add_argument("--termo", help="monta o link de busca para este cargo")
    return raiz


def main(argv: list[str] | None = None) -> int:
    for saida in (sys.stdout, sys.stderr):  # o console do Windows não usa UTF-8 por padrão
        if hasattr(saida, "reconfigure"):
            saida.reconfigure(encoding="utf-8")
    args = montar_parser().parse_args(argv)
    try:
        return int(args.funcao(App(args)))
    except ERROS as erro:
        if args.json:
            print(json.dumps({"erro": str(erro)}, ensure_ascii=False))
        else:
            print(erro, file=sys.stderr)
        return 2
