# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Juan Mathews Rebello Santos
"""Barramento de eventos (nucleo/eventos.py do TeleZapp simplificado).

A interface assina eventos; o provedor publica. Quem publica não sabe
quem escuta (desacoplamento total entre thread do provedor e thread wx).
"""
import logging
import threading

log = logging.getLogger("linkzapp.eventos")


class Barramento:
    def __init__(self):
        self._trava = threading.Lock()
        self._assinantes = {}       # nome -> [função, ...]
        self._janela = None         # wx.EvtHandler para CallAfter

    def definir_janela(self, janela):
        """Onde os eventos assinados pela interface serão entregues (sempre
        na thread do wx, via CallAfter)."""
        self._janela = janela

    def assinar(self, nome, funcao):
        with self._trava:
            self._assinantes.setdefault(nome, []).append(funcao)

    def publicar(self, nome, **dados):
        with self._trava:
            funcoes = list(self._assinantes.get(nome, ()))
        for funcao in funcoes:
            try:
                if self._janela is not None and getattr(funcao, "na_interface", False):
                    # entregue na thread do wx
                    self._janela.CallAfter(funcao, **dados)
                else:
                    funcao(**dados)
            except TypeError:
                log.exception("assinante de %s com assinatura errada", nome)
            except Exception:
                log.exception("assinante de %s explodiu", nome)
