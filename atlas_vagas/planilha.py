"""A planilha de acompanhamento: um CSV que abre no Excel, uma linha por vaga.

A pessoa pode editar o arquivo à vontade; colunas criadas por ela são preservadas.
O envio passa por um porteiro: sem aprovação registrada, `iniciar_envio` recusa.
"""

import csv
import io
import os
import re
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from atlas_vagas.texto import normalizar
from atlas_vagas.vaga import chave, empresa_oculta, link_limpo

REVISAO, APROVADA, PENDENTE, ENVIADA = "Em revisão", "Aprovada", "Pendente", "Enviada"
PROCESSO, ENTREVISTA, PROPOSTA = "Em processo", "Entrevista", "Proposta"
RECUSADA, ENCERRADA, PULADA = "Recusada", "Encerrada", "Pulada"
STATUS = (
    REVISAO, APROVADA, PENDENTE, ENVIADA, PROCESSO, ENTREVISTA, PROPOSTA, RECUSADA,
    ENCERRADA, PULADA,
)  # fmt: skip
RESPONDIDAS = (PROCESSO, ENTREVISTA, PROPOSTA, RECUSADA)
SEM_CONFIRMACAO = "envio sem confirmação: confira no site antes de tentar de novo"

COLUNAS = (
    "id", "status", "empresa", "cargo", "nota", "local", "modalidade", "contrato", "senioridade",
    "salario", "site", "link", "curriculo", "alerta", "falta", "motivo", "encontrada_em",
    "aprovada_em", "tentativa_em", "enviada_em", "followup_em", "resposta_em", "entrevista_em",
)  # fmt: skip

Linha = dict[str, str]


class ErroPlanilha(ValueError):
    """Pedido que a planilha não pode atender; a mensagem é para a pessoa."""


@dataclass
class Planilha:
    caminho: Path
    linhas: list[Linha]
    colunas: list[str]

    @classmethod
    def abrir(cls, caminho: Path) -> "Planilha":
        if not caminho.exists():
            return cls(caminho, [], list(COLUNAS))
        bruto = caminho.read_bytes()
        try:
            texto = bruto.decode("utf-8-sig")
        except UnicodeDecodeError:  # o Excel pode salvar em ANSI
            texto = bruto.decode("cp1252")
        if not texto.strip():
            return cls(caminho, [], list(COLUNAS))
        cabecalho = texto.splitlines()[0]
        separador = ";" if cabecalho.count(";") >= cabecalho.count(",") else ","
        leitor = csv.DictReader(io.StringIO(texto, newline=""), delimiter=separador)
        nomes = [n for n in (leitor.fieldnames or []) if n]
        if "id" not in nomes or "status" not in nomes:
            raise ErroPlanilha(f"{caminho.name} perdeu as colunas `id` e `status`.")
        linhas = [
            {n: _ler_celula(linha.get(n) or "") for n in nomes}
            for linha in leitor
            if any((v or "").strip() for v in linha.values() if isinstance(v, str))
        ]
        colunas = nomes + [c for c in COLUNAS if c not in nomes]
        for linha in linhas:
            for coluna in colunas:
                linha.setdefault(coluna, "")
        ids = Counter(linha["id"] for linha in linhas)
        if repetidos := [i for i, n in ids.items() if n > 1]:
            raise ErroPlanilha(f"Há linhas com o mesmo id: {', '.join(repetidos)}.")
        return cls(caminho, linhas, colunas)

    def salvar(self) -> None:
        saida = io.StringIO(newline="")
        escritor = csv.DictWriter(saida, self.colunas, delimiter=";", lineterminator="\r\n")
        escritor.writeheader()
        for linha in self.linhas:
            escritor.writerow({c: _escrever_celula(linha.get(c, "")) for c in self.colunas})
        temporario = self.caminho.with_suffix(".tmp")
        try:
            temporario.write_bytes(saida.getvalue().encode("utf-8-sig"))
            os.replace(temporario, self.caminho)
        except PermissionError as erro:
            temporario.unlink(missing_ok=True)
            raise ErroPlanilha(
                f"Não consegui gravar {self.caminho.name}. Feche a planilha no Excel e repita."
            ) from erro

    def achar(self, id_: str) -> Linha:
        for linha in self.linhas:
            if linha["id"] == str(id_).strip().lstrip("#"):
                return linha
        raise ErroPlanilha(f"Não existe vaga com id {id_}.")

    def duplicada(self, *, link: str, empresa: str, titulo: str, local: str) -> Linha | None:
        limpo = link_limpo(link)
        alvo = chave(empresa, titulo, local)
        # Várias empresas "Confidencial" anunciam o mesmo cargo: aí só o link identifica.
        comparavel = not empresa_oculta(empresa)
        for linha in self.linhas:
            if limpo and link_limpo(linha["link"]) == limpo:
                return linha
            if comparavel and chave(linha["empresa"], linha["cargo"], linha["local"]) == alvo:
                return linha
        return None

    def registrar(self, dados: Linha, hoje: date) -> Linha:
        maior = max((int(x["id"]) for x in self.linhas if x["id"].isdigit()), default=0)
        linha = {c: "" for c in self.colunas}
        linha.update(dados)
        linha["id"] = str(maior + 1)
        linha["encontrada_em"] = escrever_data(hoje)
        self.linhas.append(linha)
        return linha

    def aprovar(self, id_: str, hoje: date, *, mesmo_suspeita: bool = False) -> Linha:
        linha = self.achar(id_)
        if linha["status"] not in (REVISAO, PULADA, APROVADA) and not (
            linha["status"] == PENDENTE and not linha["tentativa_em"]
        ):
            raise ErroPlanilha(f"Vaga {id_} está como {linha['status']}; não há o que aprovar.")
        if linha["alerta"].startswith("suspeita") and not mesmo_suspeita:
            raise ErroPlanilha(
                f"Vaga {id_} tem sinais de golpe ({linha['alerta']}). "
                "Se a pessoa conferiu e quer seguir, repita com --mesmo-suspeita."
            )
        linha.update(status=APROVADA, aprovada_em=escrever_data(hoje), motivo="")
        return linha

    def iniciar_envio(self, id_: str, hoje: date, limite: int, politica: str) -> Linha:
        """Porteiro. Grava a tentativa ANTES do clique: se algo cair, a vaga fica incerta."""
        linha = self.achar(id_)
        if linha["tentativa_em"] and linha["status"] == PENDENTE:
            raise ErroPlanilha(f"Vaga {id_}: {SEM_CONFIRMACAO}.")
        if linha["status"] != APROVADA or not linha["aprovada_em"]:
            raise ErroPlanilha(f"Vaga {id_} ainda não foi aprovada pela pessoa. Nada foi enviado.")
        if politica == "fora":
            raise ErroPlanilha("Este site fica fora do Atlas Vagas. A pessoa se candidata por lá.")
        if politica == "manual":
            raise ErroPlanilha(
                "Os termos deste site proíbem automatizar a candidatura. Entregue os textos "
                "prontos; a pessoa preenche e envia. Depois rode: "
                f"marcar {linha['id']} enviada --por-mim"
            )
        if politica == "pessoa":
            raise ErroPlanilha(
                "Neste site quem clica em enviar é a pessoa. Deixe tudo preenchido, peça o "
                f"clique dela e depois rode: marcar {linha['id']} enviada --por-mim"
            )
        if (feitas := self.enviadas_em(hoje)) >= limite:
            raise ErroPlanilha(f"Limite de {limite} envios por dia atingido ({feitas} hoje).")
        linha.update(status=PENDENTE, tentativa_em=escrever_data(hoje), motivo=SEM_CONFIRMACAO)
        return linha

    def enviadas_em(self, dia: date) -> int:
        colunas = ("enviada_em", "tentativa_em")
        return sum(1 for x in self.linhas if dia in [ler_data(x[c]) for c in colunas])

    def reabrir(self, id_: str) -> Linha:
        """A pessoa conferiu no site que a tentativa anterior não chegou."""
        linha = self.achar(id_)
        if linha["status"] != PENDENTE or not linha["tentativa_em"]:
            raise ErroPlanilha(f"Vaga {id_} não tem envio sem confirmação.")
        linha.update(status=APROVADA, tentativa_em="", motivo="")
        return linha

    def marcar(
        self, id_: str, status: str, hoje: date, *, por_mim: bool = False, motivo: str = ""
    ) -> Linha:
        linha = self.achar(id_)
        if status in (REVISAO, APROVADA):
            raise ErroPlanilha("Use `aprovar` ou `reabrir` para isso.")
        ja_enviada = bool(linha["enviada_em"])
        if status == ENVIADA and not ja_enviada:
            if not por_mim and not linha["tentativa_em"]:
                raise ErroPlanilha(
                    f"Vaga {id_} não passou por `enviar`. Se a própria pessoa enviou, "
                    "use --por-mim."
                )
            linha["enviada_em"] = escrever_data(hoje)
        if status in RESPONDIDAS:
            if not ja_enviada:
                raise ErroPlanilha(f"Vaga {id_} ainda não foi enviada; marque como enviada antes.")
            linha["resposta_em"] = linha["resposta_em"] or escrever_data(hoje)
            if status == ENTREVISTA:
                linha["entrevista_em"] = linha["entrevista_em"] or escrever_data(hoje)
        if status == ENCERRADA and not ja_enviada:
            raise ErroPlanilha(f"Vaga {id_} ainda não foi enviada; use `pular`.")
        if status == PULADA and ja_enviada:
            raise ErroPlanilha(f"Vaga {id_} já foi enviada; não dá para pular.")
        linha.update(status=status, motivo=motivo)
        return linha

    def funil(self) -> dict[str, int]:
        contagem = Counter(x["status"] for x in self.linhas)
        return {s: contagem.get(s, 0) for s in STATUS}


def ler_status(texto: str) -> str:
    alvo = normalizar(texto).replace("_", " ").replace("-", " ")
    for status in STATUS:
        if normalizar(status) == alvo:
            return status
    raise ErroPlanilha(f"Status {texto!r} não existe. Use: {', '.join(STATUS)}.")


def ler_data(texto: str) -> date | None:
    for formato in ("%d/%m/%Y", "%Y-%m-%d", "%d/%m/%y"):
        try:
            return datetime.strptime((texto or "").strip(), formato).date()
        except ValueError:
            continue
    return None


def escrever_data(dia: date) -> str:
    return dia.strftime("%d/%m/%Y")


def _escrever_celula(valor: str) -> str:
    """Anúncio é texto de terceiros: nada dele pode virar fórmula no Excel."""
    limpo = re.sub(r"\s+", " ", str(valor)).strip()
    return f"'{limpo}" if limpo[:1] in ("=", "+", "-", "@") else limpo


def _ler_celula(valor: str) -> str:
    valor = valor.strip()
    return valor[1:] if valor[:1] == "'" and valor[1:2] in ("=", "+", "-", "@") else valor
