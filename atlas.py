"""Porta de entrada: `python atlas.py checar`. Não precisa instalar nada além do Python."""

import sys

if sys.version_info < (3, 11):  # noqa: UP036 - o aviso é para quem tem Python antigo
    sys.exit("O Atlas Vagas precisa do Python 3.11 ou mais novo: python.org/downloads")

from atlas_vagas.cli import main

if __name__ == "__main__":
    sys.exit(main())
