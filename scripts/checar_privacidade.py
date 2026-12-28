"""Impede que dado pessoal real entre no repositório. Roda no CI e antes do commit.

Além dos formatos conhecidos, procura os termos de `.privado.txt` (um por linha), que cada
pessoa cria na própria máquina com seu nome, endereço etc. e nunca é versionado.
"""

import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
_CPF = re.compile(r"(?<!\d)\d{3}\.\d{3}\.\d{3}-\d{2}(?!\d)|(?<![\d.])\d{11}(?!\d)")
_TELEFONE = re.compile(r"\(\d{2}\)\s?9?\d{4}-?\d{4}|\+55[\d\s()-]{10,}")
_CEP = re.compile(r"(?<!\d)\d{5}-\d{3}(?!\d)")
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_EMAIL_FICTICIO = re.compile(
    r"@((.+\.)?(example|exemplo)\.(com|org|com\.br)|users\.noreply\.github\.com)$"
)
_BINARIOS = {".png", ".jpg", ".gif", ".webp", ".ico"}
_PROIBIDOS = {".pdf", ".docx", ".doc", ".csv", ".xlsx"}


def cpf_valido(texto: str) -> bool:
    n = [int(c) for c in texto if c.isdigit()]
    if len(n) != 11 or len(set(n)) == 1:
        return False
    for tamanho in (9, 10):
        soma = sum(d * (tamanho + 1 - i) for i, d in enumerate(n[:tamanho]))
        if soma * 10 % 11 % 10 != n[tamanho]:
            return False
    return True


def achar(texto: str, privados: list[str]) -> list[str]:
    """Descreve o tipo do problema sem repetir o dado, para ele não ir parar no log."""
    achados = []
    if any(cpf_valido(x) for x in _CPF.findall(texto)):
        achados.append("CPF válido")
    if any(len(set(re.sub(r"\D", "", x)[-8:])) > 1 for x in _TELEFONE.findall(texto)):
        achados.append("telefone")
    if any(x != "00000-000" for x in _CEP.findall(texto)):
        achados.append("CEP")
    if any(not _EMAIL_FICTICIO.search(x.lower()) for x in _EMAIL.findall(texto)):
        achados.append("e-mail real (use @exemplo.com)")
    minusculo = texto.casefold()
    achados += [f"termo {i} de .privado.txt" for i, p in enumerate(privados, 1) if p in minusculo]
    return achados


def arquivos() -> list[Path]:
    saida = subprocess.run(  # noqa: S603
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],  # noqa: S607
        cwd=RAIZ,
        capture_output=True,
        check=True,
    ).stdout.decode("utf-8")
    return [RAIZ / nome for nome in saida.split("\0") if nome]


def main() -> int:
    lista = RAIZ / ".privado.txt"
    linhas = lista.read_text(encoding="utf-8").splitlines() if lista.exists() else []
    privados = [x.strip().casefold() for x in linhas if x.strip()]
    problemas = []
    for arquivo in arquivos():
        nome = arquivo.relative_to(RAIZ).as_posix()
        if not arquivo.is_file() or arquivo.suffix.lower() in _BINARIOS:
            continue
        if arquivo.suffix.lower() in _PROIBIDOS:
            problemas.append(f"{nome}: tipo de arquivo que costuma ter dado pessoal")
            continue
        for i, linha in enumerate(arquivo.read_text(encoding="utf-8").splitlines(), 1):
            problemas += [f"{nome}:{i}: {p}" for p in achar(linha, privados)]
    print("\n".join(problemas) or "Nenhum dado pessoal encontrado.")
    return 1 if problemas else 0


if __name__ == "__main__":
    sys.exit(main())
