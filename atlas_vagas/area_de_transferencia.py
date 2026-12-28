"""Copia um documento por poucos segundos, só quando a pessoa pede no terminal dela."""

import sys
import time

from atlas_vagas import cofre

SEGUNDOS = 45


def copiar_por(texto: str) -> None:
    if sys.platform != "win32":
        raise cofre.CofreInvalido("Copiar ainda só funciona no Windows.")
    from atlas_vagas import windows

    numero = windows.copiar(texto)
    try:
        time.sleep(SEGUNDOS)
    except KeyboardInterrupt:
        pass  # Ctrl+C só adianta a limpeza
    finally:
        windows.limpar_se_for(numero)
