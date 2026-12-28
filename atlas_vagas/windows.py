"""Chamadas ao Windows: proteção de dados (DPAPI) e área de transferência."""

import sys

if sys.platform != "win32":
    raise ImportError("só no Windows")

import ctypes
from ctypes import wintypes

from atlas_vagas import cofre

_TEXTO, _MOVEL, _SEM_JANELA = 13, 0x0002, 0x1
_ENTROPIA = b"atlas-vagas/cadastro/1"
_crypt = ctypes.WinDLL("crypt32", use_last_error=True)
_kernel = ctypes.WinDLL("kernel32", use_last_error=True)
_user = ctypes.WinDLL("user32", use_last_error=True)


class _Bloco(ctypes.Structure):
    _fields_ = [("tamanho", wintypes.DWORD), ("dados", ctypes.POINTER(ctypes.c_char))]


for _f in (_crypt.CryptProtectData, _crypt.CryptUnprotectData):
    _f.argtypes = [
        ctypes.POINTER(_Bloco), ctypes.c_void_p, ctypes.POINTER(_Bloco), ctypes.c_void_p,
        ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(_Bloco),
    ]  # fmt: skip
    _f.restype = wintypes.BOOL
_kernel.LocalFree.argtypes = [ctypes.c_void_p]
_kernel.LocalFree.restype = ctypes.c_void_p
_kernel.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
_kernel.GlobalAlloc.restype = ctypes.c_void_p
_kernel.GlobalFree.argtypes = [ctypes.c_void_p]
_kernel.GlobalFree.restype = ctypes.c_void_p
_kernel.GlobalLock.argtypes = [ctypes.c_void_p]
_kernel.GlobalLock.restype = ctypes.c_void_p
_kernel.GlobalUnlock.argtypes = [ctypes.c_void_p]
_user.OpenClipboard.argtypes = [wintypes.HWND]
_user.SetClipboardData.argtypes = [wintypes.UINT, ctypes.c_void_p]
_user.SetClipboardData.restype = ctypes.c_void_p
_user.RegisterClipboardFormatW.argtypes = [wintypes.LPCWSTR]
_user.RegisterClipboardFormatW.restype = wintypes.UINT
_user.GetClipboardSequenceNumber.restype = wintypes.DWORD


class ProtecaoDoWindows:
    def fechar(self, dados: bytes) -> bytes:
        return self._chamar(_crypt.CryptProtectData, dados)

    def abrir(self, dados: bytes) -> bytes:
        return self._chamar(_crypt.CryptUnprotectData, dados)

    @staticmethod
    def _chamar(funcao: "ctypes._NamedFuncPointer", dados: bytes) -> bytes:
        entrada = _Bloco(len(dados), ctypes.create_string_buffer(dados, len(dados)))
        extra = _Bloco(len(_ENTROPIA), ctypes.create_string_buffer(_ENTROPIA, len(_ENTROPIA)))
        saida = _Bloco()
        if not funcao(
            ctypes.byref(entrada), None, ctypes.byref(extra), None, None, _SEM_JANELA,
            ctypes.byref(saida),
        ):  # fmt: skip
            raise cofre.CofreInvalido("O Windows não abriu o cofre: ele é de outra conta ou PC.")
        try:
            return ctypes.string_at(saida.dados, saida.tamanho)
        finally:
            _kernel.LocalFree(saida.dados)


def copiar(texto: str) -> int:
    """Copia fora do histórico (Win+V) e da nuvem. Devolve o número desta cópia."""
    _abrir()
    try:
        _user.EmptyClipboard()
        # Primeiro os avisos de "não guarde": se algum falhar, o texto nem chega a ser copiado.
        for nome in (
            "ExcludeClipboardContentFromMonitorProcessing",
            "CanIncludeInClipboardHistory",
            "CanUploadToCloudClipboard",
        ):
            _por(_user.RegisterClipboardFormatW(nome), bytes(4))
        _por(_TEXTO, texto.encode("utf-16-le") + b"\0\0")
    finally:
        _user.CloseClipboard()
    return int(_user.GetClipboardSequenceNumber())


def limpar_se_for(numero: int) -> bool:
    """Apaga só se a pessoa não copiou outra coisa depois."""
    if int(_user.GetClipboardSequenceNumber()) != numero:
        return False
    _abrir()
    try:
        _user.EmptyClipboard()
    finally:
        _user.CloseClipboard()
    return True


def _abrir() -> None:
    if not _user.OpenClipboard(None):
        raise cofre.CofreInvalido("A área de transferência está ocupada. Tente de novo.")


def _por(formato: int, dados: bytes) -> None:
    memoria = _kernel.GlobalAlloc(_MOVEL, len(dados))
    if not formato or not memoria:
        raise cofre.CofreInvalido("O Windows não deixou copiar.")
    ctypes.memmove(_kernel.GlobalLock(memoria), dados, len(dados))
    _kernel.GlobalUnlock(memoria)
    if not _user.SetClipboardData(formato, memoria):
        _kernel.GlobalFree(memoria)
        raise cofre.CofreInvalido("O Windows não deixou copiar.")
