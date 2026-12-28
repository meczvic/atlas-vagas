"""Comparação de textos: caixa, acento, plural e gênero não mudam o resultado."""

import re
import unicodedata

_ALIASES: tuple[tuple[str, ...], ...] = (
    ("javascript", "js"),
    ("typescript", "ts"),
    ("postgresql", "postgres"),
    ("node.js", "nodejs", "node"),
    ("next.js", "nextjs"),
    ("react", "react.js", "reactjs"),
    ("vue", "vue.js", "vuejs"),
    ("kubernetes", "k8s"),
    ("pacote office", "ms office", "microsoft office"),
    ("power bi", "powerbi"),
)

# Curtos demais para valer como palavra solta: só contam em frase explícita.
_AMBIGUOS: dict[str, tuple[str, ...]] = {
    "go": ("golang", "linguagem go", "go lang"),
    "golang": ("golang", "linguagem go", "go lang"),
    "c": ("linguagem c",),
    "r": ("linguagem r",),
}

_LETRAS = "a-z0-9_+#"

VAZIAS = frozenset(
    "a o as os um uma de da do das dos e em no na nos nas para por com que se voce sua seu "
    "suas seus ao aos ou the of and to in for your you is are nosso nossa qual quais como "
    "me te sobre ja foi ser ter sao".split()
)


def normalizar(texto: str) -> str:
    """Minúsculas, sem acento e com espaços simples."""
    decomposto = unicodedata.normalize("NFKD", texto or "")
    sem_acento = "".join(c for c in decomposto if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", sem_acento.casefold()).strip()


def grafias(termo: str) -> tuple[str, ...]:
    """Todas as formas de escrever o mesmo termo (já normalizado)."""
    if termo in _AMBIGUOS:
        return _AMBIGUOS[termo]
    for grupo in _ALIASES:
        if termo in grupo:
            return grupo
    return (termo,)


def contem(termo: str, texto: str) -> bool:
    """O termo aparece no texto como palavra inteira ("java" não casa em "javascript")."""
    termo, texto = normalizar(termo), normalizar(texto)
    if not termo:
        return False
    if termo == texto:
        return True
    return any(
        re.search(rf"(?<![{_LETRAS}]){re.escape(g)}(?![{_LETRAS}])", texto) for g in grafias(termo)
    )


def raiz(palavra: str) -> str:
    """Tira plural e gênero: desenvolvedoras -> desenvolvedor, técnica -> tecnic."""
    if len(palavra) <= 3:
        return palavra
    for fim in ("oras", "ores", "ora"):
        if palavra.endswith(fim):
            return palavra[: -len(fim)] + "or"
    if palavra.endswith("s"):
        palavra = palavra[:-1]
    return palavra[:-1] if palavra[-1] in "aoe" else palavra


def raizes(texto: str) -> set[str]:
    palavras = re.findall(r"[a-z0-9+#]+", normalizar(texto))
    return {raiz(p) for p in palavras if p not in VAZIAS}
