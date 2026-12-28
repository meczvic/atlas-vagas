"""A pasta de dados da pessoa. Fica na máquina dela e nunca dentro de um repositório Git."""

import os
import shutil
from pathlib import Path

MODELOS = Path(__file__).resolve().parent.parent / "modelos"
VARIAVEL = "ATLAS_VAGAS_DIR"


class PastaInsegura(ValueError):
    """A pasta escolhida poderia publicar dados pessoais por engano."""


def localizar(escolhida: str | None = None) -> Path:
    # O nome é diferente do repositório de propósito: `git clone` na pasta do usuário
    # criaria `atlas-vagas`, e os dados pessoais cairiam dentro do repositório.
    pasta = Path(escolhida or os.environ.get(VARIAVEL) or Path.home() / "meu-atlas")
    return pasta.expanduser().resolve()


def dentro_de_git(pasta: Path) -> Path | None:
    return next((p for p in (pasta, *pasta.parents) if (p / ".git").exists()), None)


def exigir_segura(pasta: Path) -> None:
    if repositorio := dentro_de_git(pasta):
        raise PastaInsegura(
            f"{pasta} está dentro do repositório Git {repositorio}. Seus dados poderiam ser "
            "publicados por engano. Escolha outra pasta com --pasta."
        )


def criar(pasta: Path) -> list[Path]:
    """Copia os modelos sem nunca sobrescrever o que a pessoa já preencheu."""
    exigir_segura(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    for nome in ("curriculos", "vagas", "sites"):
        (pasta / nome).mkdir(exist_ok=True)
    novos = []
    for nome in ("perfil.toml", "respostas.toml"):
        destino = pasta / nome
        if not destino.exists():
            shutil.copyfile(MODELOS / nome, destino)
            novos.append(destino)
    return novos
