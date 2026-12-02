# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Juan Mathews Rebello Santos
"""Fala direta pelo NVDA ou pelo JAWS — herdado do TeleZapp (GPL-3.0-or-later).

Mesma técnica do TeleZapp (telezapp/acessibilidade/fala.py): a DLL
nvdaControllerClient (que vem no accessible_output2) por ctypes, e o JAWS
pelo COM FreedomSci.JawsApi. O leitor é escolhido a cada fala.
"""
import atexit
import ctypes
import importlib.util
import logging
import os
import struct
import threading

try:
    import winsound
except ImportError:  # fora do Windows (testes)
    winsound = None

log = logging.getLogger("linkzapp.fala")


class Fala:
    def __init__(self):
        self.lib = None          # DLL do NVDA
        self.motivo = ""
        self._jaws_local = threading.local()   # um objeto COM por thread
        self.leitor = ""         # "nvda" ou "jaws": o da última fala
        self._carregar()

    def _carregar(self):
        try:
            spec = importlib.util.find_spec("accessible_output2")
            if spec is None or not spec.origin:
                self.motivo = "pacote accessible_output2 não instalado"
                return
            nome = ("nvdaControllerClient64.dll"
                    if struct.calcsize("P") == 8
                    else "nvdaControllerClient32.dll")
            caminho = os.path.join(os.path.dirname(spec.origin), "lib", nome)
            if not os.path.isfile(caminho):
                self.motivo = "DLL não encontrada"
                return
            lib = ctypes.WinDLL(caminho)
            lib.nvdaController_speakText.argtypes = [ctypes.c_wchar_p]
            self.lib = lib
        except Exception as e:  # pragma: no cover - depende do Windows
            self.motivo = f"erro ao carregar a DLL: {e!r}"
        finally:
            if self.motivo:
                log.info("fala direta pelo NVDA indisponível: %s", self.motivo)

    # ---- NVDA
    def _nvda_ativo(self):
        if self.lib is None:
            return False
        try:
            return self.lib.nvdaController_testIfRunning() == 0
        except Exception:
            return False

    def _falar_nvda(self, texto):
        if not self._nvda_ativo():
            return False
        try:
            # a DLL é chamada fora do caminho do input do sistema: fala não
            # trava teclado (lição do TeleZapp/eternalrecorder)
            self.lib.nvdaController_speakText(texto)
            self.leitor = "nvda"
            return True
        except Exception:
            log.exception("fala NVDA falhou")
            return False

    # ---- JAWS
    @staticmethod
    def _jaws_rodando():
        try:
            return bool(ctypes.windll.user32.FindWindowW("JFWUI2", None))
        except Exception:
            return False

    def _jaws(self):
        """O objeto COM do JAWS desta thread, ou None."""
        if not self._jaws_rodando():
            return None
        jaws = getattr(self._jaws_local, "obj", None)
        if jaws is not None:
            return jaws
        try:
            import comtypes.client
            jaws = comtypes.client.CreateObject("FreedomSci.JawsApi")
            self._jaws_local.obj = jaws
            return jaws
        except Exception:
            log.exception("JAWS COM não criou")
            self._jaws_local.obj = None
            return None

    def _falar_jaws(self, texto):
        jaws = self._jaws()
        if jaws is None:
            return False
        try:
            jaws.SayString(texto, False)
            self.leitor = "jaws"
            return True
        except Exception:
            log.exception("fala JAWS falhou")
            return False

    # ---- pública
    def falar(self, texto, cortar=True):
        """Fala o texto pelo NVDA (preferido) ou pelo JAWS. Devolve o leitor
        usado, ou '' se ninguém falou."""
        if not texto:
            return ""
        for tentativa in (self._falar_nvda, self._falar_jaws):
            if tentativa(texto):
                return self.leitor
        return ""

    def parar(self):
        """Corta a fala corrente (só o NVDA tem isso via DLL)."""
        if self.lib is not None and self._nvda_ativo():
            try:
                self.lib.nvdaController_cancelSpeech()
            except Exception:
                pass
