"""Campos cadastrais: reconhece o rótulo, confere a página e aplica a máscara.

Número de documento (CPF, RG) é reconhecido, mas nunca sai daqui para o agente: a pessoa cola
com o comando `copiar`. Nenhuma mensagem de erro repete o valor.
"""

import ipaddress
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date
from typing import Any
from urllib.parse import urlsplit

from atlas_vagas import sites
from atlas_vagas.texto import normalizar

DOCUMENTOS = ("cpf", "rg")
CAMPOS = {
    "nome": "Nome completo",
    "primeiro_nome": "Primeiro nome, como nos documentos",
    "sobrenome": "Sobrenome completo",
    "email": "E-mail",
    "telefone": "Telefone com DDD",
    "nascimento": "Data de nascimento (dd/mm/aaaa)",
    "cep": "CEP",
    "endereco": "Rua ou avenida",
    "numero": "Número do endereço",
    "complemento": "Complemento",
    "bairro": "Bairro",
    "cidade": "Cidade",
    "estado": "Estado (UF)",
    "nome_mae": "Nome da mãe",
    "nome_pai": "Nome do pai",
    "cpf": "CPF",
    "rg": "RG",
    "orgao_emissor": "Órgão emissor do RG",
    "uf_emissor": "UF de emissão do RG",
    "data_emissao": "Data de emissão do RG (dd/mm/aaaa)",
}
DO_PERFIL = ("nome", "email", "telefone", "cidade", "estado")  # moram em perfil.toml, não no cofre

# Montados com os campos guardados. Primeiro nome não entra: "Ana Clara" seria adivinhação.
DERIVADOS = ("ddd", "telefone_sem_ddd", "rua_e_numero", "endereco_completo")

_DATAS = ("nascimento", "data_emissao")
_UFS = frozenset(
    "AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO".split()
)
_NOMES = {
    "nome": ("nome", "nome completo", "nome e sobrenome"),
    "primeiro_nome": ("primeiro nome",),
    "sobrenome": ("sobrenome", "ultimo nome", "sobrenome completo"),
    "ddd": ("ddd", "codigo de area"),
    "endereco_completo": ("endereco completo", "endereco residencial completo"),
    "email": ("email", "e-mail", "endereco de email", "email pessoal", "email para contato"),
    "telefone": (
        "telefone", "celular", "telefone celular", "numero de telefone", "numero de celular",
        "telefone com ddd", "celular com ddd", "ddd telefone", "telefone para contato", "whatsapp",
        "telefone whatsapp", "celular whatsapp",
    ),
    "nascimento": ("data de nascimento", "nascimento", "dt nascimento"),
    "cep": ("cep", "codigo de enderecamento postal", "codigo postal"),
    "endereco": (
        "endereco", "logradouro", "rua", "avenida", "rua avenida", "endereco residencial",
        "rua ou avenida", "endereco rua",
    ),
    "numero": ("numero endereco", "numero residencia", "numero casa", "numero imovel"),
    "complemento": ("complemento", "complemento endereco"),
    "bairro": ("bairro",),
    "cidade": ("cidade", "municipio", "cidade residencia", "cidade onde mora"),
    "estado": ("estado", "uf", "estado uf", "estado residencia", "estado onde mora"),
    "nome_mae": ("nome da mae", "nome completo da mae", "mae", "filiacao mae"),
    "nome_pai": ("nome do pai", "nome completo do pai", "pai", "filiacao pai"),
    "cpf": ("cpf", "cadastro de pessoa fisica", "cpf cadastro de pessoa fisica", "numero cpf"),
    "rg": (
        "rg", "registro geral", "rg registro geral", "carteira de identidade", "numero rg",
        "cedula de identidade", "rg carteira de identidade", "identidade rg",
    ),
    "orgao_emissor": (
        "orgao emissor", "orgao expedidor", "orgao emissor rg", "orgao expedidor rg",
    ),
    "uf_emissor": (
        "uf emissao", "uf emissor", "uf rg", "uf emissao rg", "uf orgao emissor", "uf expedicao",
        "uf orgao expedidor", "estado emissao", "estado emissor", "estado emissao rg",
    ),
    "data_emissao": (
        "data emissao", "data expedicao", "data emissao rg", "data expedicao rg",
        "dt emissao", "dt expedicao",
    ),
}  # fmt: skip
# Palavras de cortesia e instrução. O resto do rótulo precisa bater inteiro: "CPF do cônjuge"
# e "nome da empresa" não podem virar o dado da pessoa.
_CORTESIA = frozenset(
    "por favor nos me informe informar digite digitar insira preencha escreva qual o a os as seu "
    "sua de do da com ou somente so apenas numeros digitos obrigatorio aqui campo candidato "
    "candidata".split()
)
_PROIBIDO = re.compile(
    r"\b(senha|pin|token|otp|codigo de (verificacao|autenticacao|acesso|seguranca)|cvv|cartao"
    r"|dados bancarios|banco|agencia|conta (bancaria|corrente|poupanca)|chave pix|pix"
    r"|renda familiar|limite de credito)\b"
)
_DOCUMENTO = re.compile(
    r"\b(cpf|rg|cnh|habilitacao|pis|pasep|nis|ctps|carteira de trabalho|passaporte"
    r"|titulo de eleitor|reservista|registro geral|carteira de identidade|cedula de identidade"
    r"|documentos?( de identificacao| de identidade| pessoa\w+)?)\b"
)


class CadastroInvalido(ValueError):
    """Valor ou pedido de campo que não serve."""


class PaginaRecusada(ValueError):
    """Endereço onde nenhum dado pessoal pode ser preenchido."""


@dataclass(frozen=True)
class Rotulo:
    tipo: str  # cadastro | documento | proibido | desconhecido
    campo: str = ""


def _palavras(texto: str) -> frozenset[str]:
    # O "e" conta: "órgão emissor e UF" pede duas coisas e não pode receber só uma.
    limpo = normalizar(texto).replace("e-mail", "email").replace("qual e ", "qual ")
    return frozenset(p for p in re.findall(r"[a-z]+", limpo) if p not in _CORTESIA)


_POR_PALAVRAS = {_palavras(n): campo for campo, nomes in _NOMES.items() for n in nomes}


def reconhecer(rotulo: str) -> Rotulo:
    normal = normalizar(rotulo)
    if _PROIBIDO.search(normal):
        return Rotulo("proibido")
    if campo := _campo(re.sub(r"\(?\bdd/mm/(a+|y+)\)?", "", normal)):
        return Rotulo("documento" if campo in DOCUMENTOS else "cadastro", campo)
    return Rotulo("documento" if _DOCUMENTO.search(normal) else "desconhecido")


def _campo(normal: str) -> str:
    """Partes com barra só valem se todas disserem o mesmo: "Estado/UF" sim, "Cidade/UF" não."""
    partes = {_POR_PALAVRAS.get(_palavras(p), "") for p in normal.split("/")}
    return partes.pop() if len(partes) == 1 else ""


# --- valores ------------------------------------------------------------------------


def cpf_valido(texto: str) -> bool:
    n = [int(c) for c in texto if c.isdigit()]
    if len(n) != 11 or len(set(n)) == 1:
        return False
    for tamanho in (9, 10):
        soma = sum(d * (tamanho + 1 - i) for i, d in enumerate(n[:tamanho]))
        if soma * 10 % 11 % 10 != n[tamanho]:
            return False
    return True


def tem_cpf(texto: str) -> bool:
    achados = re.findall(r"(?<!\d)\d{3}\.\d{3}\.\d{3}-\d{2}(?!\d)|(?<![\d.])\d{11}(?!\d)", texto)
    return any(cpf_valido(x) for x in achados)


def limpar(campo: str, valor: str) -> str:
    """Confere e devolve a forma guardada. O erro diz o campo, nunca o valor."""
    if campo not in CAMPOS:
        raise CadastroInvalido(f"Não conheço o campo {campo!r}. Use {', '.join(CAMPOS)}.")
    nome, valor = CAMPOS[campo], " ".join(valor.split())
    if not valor:
        raise CadastroInvalido(f"{nome}: ficou vazio.")
    numeros = re.sub(r"\D", "", valor)
    if campo == "cpf":
        if not cpf_valido(numeros):
            raise CadastroInvalido("CPF: os números não conferem. Confira e digite de novo.")
        return numeros
    if campo == "cep":
        if len(numeros) != 8:
            raise CadastroInvalido("CEP: precisa ter 8 números.")
        return numeros
    if campo == "telefone":
        if len(numeros) in (12, 13) and numeros.startswith("55"):
            numeros = numeros[2:]
        if len(numeros) not in (10, 11):
            raise CadastroInvalido("Telefone: escreva com DDD.")
        return numeros
    if campo in ("estado", "uf_emissor"):
        if valor.upper() not in _UFS:
            raise CadastroInvalido(f"{nome}: use a sigla, como SP.")
        return valor.upper()
    if campo in _DATAS:
        return _data(valor, nome)
    return valor


def _data(valor: str, nome: str) -> str:
    if achado := re.fullmatch(r"(\d{2})/(\d{2})/(\d{4})", valor):
        dia, mes, ano = achado.groups()
        valor = f"{ano}-{mes}-{dia}"
    try:
        lida = date.fromisoformat(valor)
    except ValueError:
        raise CadastroInvalido(f"{nome}: essa data não existe.") from None
    if not date(1900, 1, 1) <= lida <= date.today():
        raise CadastroInvalido(f"{nome}: essa data não faz sentido.")
    return lida.isoformat()


def formatar(
    campo: str, valor: str, *, mascara: str = "", tamanho: int = 0, tipo: str = ""
) -> str | None:
    """Escreve como o formulário pede. None quando o valor não cabe: melhor vazio que cortado."""
    if campo in _DATAS:
        return _formatar_data(valor, mascara, tipo)
    if campo not in ("cpf", "rg", "cep", "telefone", "telefone_sem_ddd"):
        return valor if not tamanho or len(valor) <= tamanho else None

    puro = re.sub(r"[^0-9A-Za-z]", "", valor)
    if re.search(r"[9#_]|0{2}", mascara):
        if mascara.startswith("+55"):
            resto = _aplicar(puro, mascara[3:])
            escrito = resto and "+55" + resto
        else:
            escrito = _aplicar(puro, mascara)
        return escrito if escrito and (not tamanho or len(escrito) <= tamanho) else None
    bonito = {
        "cpf": f"{puro[:3]}.{puro[3:6]}.{puro[6:9]}-{puro[9:]}",
        "cep": f"{puro[:5]}-{puro[5:]}",
        "telefone": f"({puro[:2]}) {puro[2:-4]}-{puro[-4:]}",
        "telefone_sem_ddd": f"{puro[:-4]}-{puro[-4:]}",
        "rg": valor,
    }[campo]
    if tipo == "number" or (tamanho and len(bonito) > tamanho):
        return puro if not tamanho or len(puro) <= tamanho else None
    return bonito


def _aplicar(puro: str, mascara: str) -> str | None:
    if len(re.findall(r"[09#_]", mascara)) != len(puro):
        return None
    letras = iter(puro)
    return re.sub(r"[09#_]", lambda _: next(letras), mascara)


def _formatar_data(valor: str, mascara: str, tipo: str) -> str:
    ano, mes, dia = valor.split("-")
    if tipo == "date":
        return valor
    modelo = mascara.lower().replace("yyyy", "aaaa")
    if not all(modelo.count(p) == 1 for p in ("dd", "mm", "aaaa")):
        modelo = "dd/mm/aaaa"
    return modelo.replace("dd", dia).replace("mm", mes).replace("aaaa", ano)


# --- página ----------------------------------------------------------------------------


def conferir_pagina(
    pagina: str, lista: list[sites.Site], confiaveis: list[str], *, pessoa: bool = False
) -> str:
    """Devolve o endereço do site ou recusa. `pessoa`: quem preenche é ela, não o agente."""
    try:
        partes = urlsplit(pagina.strip())
        host, porta = (partes.hostname or "").lower(), partes.port
    except ValueError:
        raise PaginaRecusada("O endereço da página é suspeito: está malformado.") from None
    if partes.scheme != "https" or not host:
        raise PaginaRecusada("Só preencho em página https, com cadeado.")
    if partes.username is not None or porta not in (None, 443) or _disfarcado(host):
        raise PaginaRecusada(f"O endereço {host} é suspeito. Não preencha nada nele.")
    if sites.do_link(pagina, lista):
        politica = sites.politica(pagina, lista)
        if politica in ("manual", "fora") and not pessoa:
            raise PaginaRecusada(
                f"O agente não preenche nada em {host}: {sites.POLITICAS[politica]}."
            )
        return host
    if any(host == d or host.endswith("." + d) for d in confiaveis):
        return host
    raise PaginaRecusada(
        f"Eu não reconheci {host}. Se a pessoa conferir que é mesmo da empresa, ela pode somar "
        "o domínio em `dominios_confiaveis`, na seção [envio] do perfil.toml."
    )


def _disfarcado(host: str) -> bool:
    if not host.isascii() or host.startswith("xn--") or ".xn--" in host or "." not in host:
        return True
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return False
    return True


# --- formulário ---------------------------------------------------------------------------


def preencher(pedidos: Any, ler: Callable[[str], str], guardados: Mapping[str, object]) -> Any:
    """Para cada campo da página, o valor pronto ou o motivo de não haver um.

    `ler` só é chamado para campo cadastral; documento nem chega a ser aberto.
    """
    campos, rotulos = _pedidos(pedidos), []
    for pedido in campos:
        rotulos.append(reconhecer(pedido["rotulo"]))
    if any(r.campo in ("cep", "endereco") for r in rotulos):
        rotulos = [
            Rotulo("cadastro", "numero") if _numero_solto(p["rotulo"]) else r
            for p, r in zip(campos, rotulos, strict=True)
        ]
    rotulos = _pelo_conjunto(rotulos)
    proibidos = [p["rotulo"] for p, r in zip(campos, rotulos, strict=True) if r.tipo == "proibido"]
    saida = []
    for pedido, rotulo in zip(campos, rotulos, strict=True):
        item = {"rotulo": pedido["rotulo"], "campo": rotulo.campo, "valor": ""}
        saida.append(item | _situacao(pedido, rotulo, ler, guardados, bool(proibidos)))
    resolvidos = ("pronto", "documento")
    return {
        "parar": bool(proibidos),
        "motivo": f"A página pede algo fora do comum: {', '.join(proibidos)}." if proibidos else "",
        "campos": saida,
        "documentos": [x["rotulo"] for x in saida if x["situacao"] == "documento"],
        "pendencias": [
            x["rotulo"]
            for x, p in zip(saida, campos, strict=True)
            if p.get("obrigatorio") and x["situacao"] not in resolvidos
        ],
    }


def _pelo_conjunto(rotulos: list[Rotulo]) -> list[Rotulo]:
    """O mesmo rótulo muda de sentido pelo que está ao lado: "Nome" junto de "Sobrenome"."""
    juntos = {r.campo for r in rotulos}
    troca = {}
    if "sobrenome" in juntos:
        troca["nome"] = "primeiro_nome"
    if "ddd" in juntos:
        troca["telefone"] = "telefone_sem_ddd"
    if "numero" not in juntos:
        troca["endereco"] = "rua_e_numero"
    return [Rotulo(r.tipo, troca.get(r.campo, r.campo)) for r in rotulos]


def _montar(campo: str, ler: Callable[[str], str], guardados: Mapping[str, object]) -> str:
    """Valor de um campo, guardado ou derivado. Vazio quando falta alguma parte essencial."""

    def tem(*partes: str) -> bool:
        return all(p in guardados for p in partes)

    if campo in ("ddd", "telefone_sem_ddd"):
        if not tem("telefone"):
            return ""
        telefone = ler("telefone")
        return telefone[:2] if campo == "ddd" else telefone[2:]
    if campo in ("rua_e_numero", "endereco_completo"):
        partes = ["endereco", "numero", "complemento"]
        essenciais = ["endereco"]
        if campo == "endereco_completo":
            partes += ["bairro", "cidade", "estado"]
            essenciais += ["numero", "bairro", "cidade", "estado", "cep"]
        if not tem(*essenciais):
            return ""
        texto = ", ".join(ler(p) for p in partes if tem(p))
        if campo == "endereco_completo":
            texto += f", CEP {formatar('cep', ler('cep'))}"
        return texto
    return ler(campo) if tem(campo) else ""


def _situacao(
    pedido: dict[str, Any],
    rotulo: Rotulo,
    ler: Callable[[str], str],
    guardados: Mapping[str, object],
    parar: bool,
) -> dict[str, str]:
    if rotulo.tipo == "documento":
        if rotulo.campo in guardados:
            como = f"A pessoa cola com `copiar {rotulo.campo}` no terminal dela."
        elif rotulo.campo:
            como = "A pessoa digita este campo, ou guarda uma vez com `cadastro` e depois só cola."
        else:
            como = "A pessoa digita este campo."
        return {"situacao": "documento", "orientacao": como}
    if rotulo.tipo == "proibido":
        return {"situacao": "proibido", "orientacao": "Não preencha. Pare e conte à pessoa."}
    if rotulo.tipo == "desconhecido":
        return {"situacao": "desconhecido", "orientacao": "Não é campo de cadastro conhecido."}
    if parar:
        return {"situacao": "retido", "orientacao": "Nada é entregue enquanto a página for assim."}
    guardado = _montar(rotulo.campo, ler, guardados)
    if not guardado:
        return {"situacao": "falta", "orientacao": "Não está no cadastro. Não deduza."}
    valor = formatar(
        rotulo.campo,
        guardado,
        mascara=str(pedido.get("mascara") or ""),
        tamanho=int(pedido.get("tamanho") or 0),
        tipo=str(pedido.get("tipo") or ""),
    )
    if valor is None:
        return {"situacao": "incompativel", "orientacao": "O valor não cabe no formato pedido."}
    return {"situacao": "pronto", "orientacao": "", "valor": valor}


def conferir(pedidos: Any, preenchido: Any) -> Any:
    """Compara o que está na tela com o cadastro e devolve só o veredito, sem valores."""
    for pedido, item in zip(_pedidos(pedidos), preenchido["campos"], strict=True):
        esperado, item["valor"] = item["valor"], ""
        if item["situacao"] != "pronto":
            continue
        na_tela = str(pedido.get("valor") or "")
        if not na_tela.strip():
            item["situacao"] = "vazio"
        else:
            item["situacao"] = "certo" if _igual(na_tela, esperado) else "diferente"
    pendentes = {"vazio", "diferente"}
    preenchido["pendencias"] += [
        x["rotulo"] for x in preenchido["campos"] if x["situacao"] in pendentes
    ]
    return preenchido


def _igual(a: str, b: str) -> bool:
    return re.sub(r"[\W_]", "", normalizar(a)) == re.sub(r"[\W_]", "", normalizar(b))


def _numero_solto(rotulo: str) -> bool:
    return re.sub(r"[^a-z]", "", normalizar(rotulo)) in ("numero", "n", "no", "num", "nro")


def _pedidos(pedidos: Any) -> list[dict[str, Any]]:
    certo = isinstance(pedidos, list) and pedidos
    if not certo or not all(isinstance(p, dict) and "rotulo" in p for p in pedidos):
        raise CadastroInvalido('Use uma lista, como [{"rotulo": "CEP", "obrigatorio": true}].')
    if not all(str(p.get("tamanho") or 0).isdigit() for p in pedidos):
        raise CadastroInvalido("`tamanho` é o limite de letras do campo, só o número.")
    return [p | {"rotulo": str(p["rotulo"])} for p in pedidos]
