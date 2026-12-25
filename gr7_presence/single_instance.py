"""Impede duas cópias rodando ao mesmo tempo (mutex nomeado do Windows).

A segunda cópia não some calada: antes de sair, pede para a que está aberta mostrar a janela (um evento
nomeado). Sem isso, quem não acha o ícone na bandeja clica no atalho e nada acontece.
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes

ERROR_ALREADY_EXISTS = 183
WAIT_OBJECT_0 = 0
ASFW_ANY = 0xFFFFFFFF

_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_kernel32.CreateMutexW.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR]
_kernel32.CreateMutexW.restype = wintypes.HANDLE
_kernel32.CreateEventW.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR]
_kernel32.CreateEventW.restype = wintypes.HANDLE
_kernel32.SetEvent.argtypes = [wintypes.HANDLE]
_kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
_kernel32.WaitForSingleObject.restype = wintypes.DWORD
_kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
_user32 = ctypes.WinDLL("user32")
_user32.AllowSetForegroundWindow.argtypes = [wintypes.DWORD]


class SingleInstance:
    def __init__(self, name: str):
        self._handle = _kernel32.CreateMutexW(None, False, f"Local\\{name}")
        self.acquired = bool(self._handle) and ctypes.get_last_error() != ERROR_ALREADY_EXISTS
        self._show = _kernel32.CreateEventW(None, False, False, f"Local\\{name}Mostrar")   # volta sozinho a "não"

    def ask_to_show(self) -> None:
        """Pede para a cópia que já está aberta mostrar a janela."""
        _user32.AllowSetForegroundWindow(ASFW_ANY)     # quem clicou foi esta; sem isso, a outra abre atrás
        if self._show:
            _kernel32.SetEvent(self._show)

    def asked_to_show(self) -> bool:
        """Alguém abriu o programa de novo desde a última pergunta?"""
        return bool(self._show) and _kernel32.WaitForSingleObject(self._show, 0) == WAIT_OBJECT_0

    def release(self) -> None:
        for handle in filter(None, (self._handle, self._show)):
            _kernel32.CloseHandle(handle)
        self._handle = self._show = None
