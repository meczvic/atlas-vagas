"""Guarda o cadastro cifrado pela conta do sistema, um campo por vez.

No Windows usa a proteção de dados do próprio sistema (DPAPI): o arquivo copiado para outra
máquina ou outra conta não abre. Não protege contra um programa rodando na conta da pessoa.
"""

import base64
import json
import os
import sys
from pathlib import Path
from typing import Protocol

from atlas_vagas import cadastro, pasta

ARQUIVO = "cadastro.cofre"


class CofreInvalido(ValueError):
    """Sem proteção no sistema, arquivo estragado ou de outra conta."""


class Cifra(Protocol):
    def fechar(self, dados: bytes) -> bytes: ...
    def abrir(self, dados: bytes) -> bytes: ...


def cifra_do_sistema() -> Cifra:
    if sys.platform == "win32":
        from atlas_vagas.windows import ProtecaoDoWindows

        return ProtecaoDoWindows()
    raise CofreInvalido(
        "O cofre ainda só funciona no Windows. Aqui, use o preenchimento do seu gerenciador de "
        "senhas para CPF, RG e endereço."
    )


class Cofre:
    def __init__(self, caminho: Path) -> None:
        self.caminho = caminho

    def nomes(self) -> list[str]:
        """Quais campos estão guardados, sem abrir nenhum."""
        return [c for c in cadastro.CAMPOS if c in self._campos()]

    def ler(self, campo: str) -> str:
        fechado = self._campos().get(campo)
        if fechado is None:
            raise CofreInvalido(f"{cadastro.CAMPOS[campo]} não está no cofre.")
        try:
            return cifra_do_sistema().abrir(base64.b64decode(fechado)).decode("utf-8")
        except CofreInvalido:
            raise
        except ValueError as erro:
            raise CofreInvalido("Não consegui abrir o cofre.") from erro

    def guardar(self, campo: str, valor: str) -> None:
        pasta.exigir_segura(self.caminho.parent)
        limpo = cadastro.limpar(campo, valor)
        fechado = cifra_do_sistema().fechar(limpo.encode("utf-8"))
        self._gravar(self._campos() | {campo: base64.b64encode(fechado).decode("ascii")})

    def apagar(self, campo: str) -> None:
        self._gravar({c: v for c, v in self._campos().items() if c != campo})

    def _campos(self) -> dict[str, str]:
        if not self.caminho.exists():
            return {}
        try:
            campos = json.loads(self.caminho.read_text(encoding="utf-8"))["campos"]
        except (ValueError, KeyError, TypeError):
            campos = None
        if not isinstance(campos, dict) or not all(isinstance(v, str) for v in campos.values()):
            raise CofreInvalido(f"{self.caminho.name} está estragado. Apague e cadastre de novo.")
        return campos

    def _gravar(self, campos: dict[str, str]) -> None:
        novo = self.caminho.with_suffix(".novo")
        novo.write_text(json.dumps({"versao": 1, "campos": campos}), encoding="utf-8")
        os.replace(novo, self.caminho)
