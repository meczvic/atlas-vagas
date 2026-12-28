"""Sinais de vaga falsa. Marca e explica; quem decide é a pessoa.

Entende negação: "não cobramos taxa" é aviso de empresa séria, não sinal de golpe.
"""

import re
from dataclasses import dataclass
from urllib.parse import urlsplit

from atlas_vagas.texto import normalizar
from atlas_vagas.vaga import Vaga

_EMAIL_GRATIS = (
    "gmail", "hotmail", "outlook", "yahoo", "live", "icloud", "bol", "uol", "terra", "ig", "proton",
)  # fmt: skip
_ENCURTADORES = {
    "bit.ly", "tinyurl.com", "cutt.ly", "is.gd", "t.ly", "encurtador.com.br", "rb.gy",
}  # fmt: skip
_MENSAGEIROS = {"wa.me", "api.whatsapp.com", "chat.whatsapp.com", "t.me", "telegram.me"}

# Só conta o que é pedido AO CANDIDATO ("pague", "deve comprar"). No infinitivo solto,
# "pagar boletos" e "comprar material" são tarefas normais de um cargo.
_DEVE = r"(deve\w*|precis\w+|tera que|tem que|e necessario|e preciso)( \w+)?"
_COBRANCA = (
    r"taxa de (inscricao|cadastro|matricula|contratacao|admissao|reserva|liberacao|participacao)"
    rf"|\b(pague|deposite|transfira|{_DEVE} (pagar|depositar|transferir))\b"
    r"|\b(faca|efetue|realize|envie) (o |um |a )?(pagamento|pix|deposito|transferencia)\b"
    rf"|\b(compre|adquira|{_DEVE} (comprar|adquirir))\b[^.!?\n]{{0,30}}"
    r"\b(kit|apostila|curso|uniforme|material|chip)"
    r"|investimento inicial|curso (obrigatorio )?pago"
)
_PEDE = rf"\b(envie|mande|informe|passe|encaminhe|{_DEVE} (enviar|mandar|informar|passar))\b"
_DOCUMENTO = (
    rf"{_PEDE}[^.!?\n]{{0,40}}"
    r"\b(cpf|rg|cnh|documentos? pessoa\w+|comprovante de residencia)\b"
)
_BANCO = (
    rf"{_PEDE}[^.!?\n]{{0,40}}"
    r"\b(dados bancarios|conta bancaria|senha|cartao de credito|chave pix)\b"
)
_FACIL = (
    r"ganhe (ate )?(r\$ ?)?[\d.,]+ (reais )?(por|ao|a cada) dia|dinheiro facil|ganho facil"
    r"|renda extra facil|(curt\w+|avali\w+) [^.!?\n]{0,40}\be (ganhe|receba)\b"
    r"|sem sair de casa e ganhe|sem entrevista"
)
_MENSAGEM = (
    r"(chame|chamar|contato|entre em contato|envie|interessados)[^.!?\n]{0,40}"
    r"\b(somente|apenas|so|exclusivamente)?[^.!?\n]{0,15}\b(whatsapp|whats|zap|telegram)\b"
)
_NEGACAO = re.compile(r"\b(nao|nunca|jamais|nenhum|nenhuma|sem|desconfie|cuidado|golpe)\b")


@dataclass
class Alerta:
    peso: int
    motivo: str


@dataclass
class Verificacao:
    nivel: str  # ok | atencao | suspeita
    alertas: list[Alerta]

    @property
    def motivos(self) -> list[str]:
        return [a.motivo for a in self.alertas]


def verificar(vaga: Vaga) -> Verificacao:
    texto = normalizar(f"{vaga.titulo}. {vaga.descricao}")
    alertas: list[Alerta] = []

    def marcar(peso: int, motivo: str) -> None:
        alertas.append(Alerta(peso, motivo))

    if _afirma(_COBRANCA, texto):
        marcar(3, "pede pagamento, taxa ou compra")
    if _afirma(_BANCO, texto):
        marcar(3, "pede dados bancários ou senha")
    if _afirma(_DOCUMENTO, texto):
        marcar(2, "pede CPF ou documento antes da seleção")
    if _afirma(_FACIL, texto):
        marcar(2, "promete ganho fácil ou contratação sem entrevista")
    if _afirma(_MENSAGEM, texto):
        marcar(1, "contato por aplicativo de mensagem")

    dominio_email = vaga.contato_email.rpartition("@")[2].lower()
    emails = [dominio_email] if dominio_email else re.findall(r"[\w.+-]+@([\w-]+\.[\w.]+)", texto)
    if any(e.split(".")[0] in _EMAIL_GRATIS for e in emails):
        marcar(2, "e-mail de contato genérico, sem domínio da empresa")

    if vaga.empresa_tem_site is False:
        marcar(2, "empresa sem site")
    if not vaga.empresa or normalizar(vaga.empresa) in {"confidencial", "empresa confidencial"}:
        marcar(1, "empresa não identificada")

    dominio = (urlsplit(vaga.link).hostname or "").removeprefix("www.")
    if dominio in _ENCURTADORES:
        marcar(2, "link encurtado esconde o destino")
    if dominio in _MENSAGEIROS:
        marcar(2, "o link leva a um aplicativo de mensagem")
    if dominio.startswith("xn--") or ".xn--" in dominio:
        marcar(3, "endereço com letras trocadas, imitando outro site")

    total = sum(a.peso for a in alertas)
    nivel = "suspeita" if total >= 3 else "atencao" if total else "ok"
    return Verificacao(nivel, alertas)


def _afirma(padrao: str, texto: str) -> bool:
    """Casa o padrão só quando a frase não o está negando."""
    for achado in re.finditer(padrao, texto):
        inicio = max(texto.rfind(p, 0, achado.start()) for p in ".!?;\n") + 1
        if not _NEGACAO.search(texto[inicio : achado.start()]):
            return True
        if achado.group().startswith("sem "):  # "sem entrevista" já é o sinal
            return True
    return False
