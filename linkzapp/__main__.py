# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Juan Mathews Rebello Santos
"""Ponto de entrada do LinkZapp (`python -m linkzapp`).

Sobe o sidecar Node (ponte com a API Voyager), cria o provedor, abre a
janela wx. Sem o sidecar, a janela abre desconectada e avisa.
"""
import logging
import os
import subprocess
import sys
import time

import wx

from linkzapp import NOME, VERSAO

logging.basicConfig(
    filename=os.path.join(os.path.expanduser("~"), ".linkzapp.log"),
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("linkzapp")

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def sidecar_no_ar():
    import urllib.request
    try:
        with urllib.request.urlopen("http://127.0.0.1:8720/saudacao",
                                    timeout=2) as r:
            return r.status == 200
    except Exception:
        return False


def subir_sidecar():
    """Sobe o sidecar Node se não estiver no ar. Devolve True se ficou."""
    if sidecar_no_ar():
        return True
    caminho = os.path.join(RAIZ, "sidecar", "node_server.js")
    if not os.path.isfile(caminho):
        log.error("sidecar não encontrado: %s", caminho)
        return False
    try:
        subprocess.Popen(
            ["node", caminho],
            cwd=os.path.dirname(caminho),
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=0x08000000)  # CREATE_NO_WINDOW
    except FileNotFoundError:
        log.error("Node.js não encontrado no PATH")
        return False
    for _ in range(20):
        time.sleep(0.5)
        if sidecar_no_ar():
            return True
    return False


def main():
    app = wx.App(False)

    if not subir_sidecar():
        wx.MessageBox(
            "O sidecar do LinkedIn (Node.js) não subiu.\n\n"
            "Instale o Node.js 18+ e as dependências da pasta sidecar "
            "(npm install). O app abre, mas sem conectar.",
            NOME, wx.ICON_WARNING)

    from linkzapp.provedores.voyager import ProvedorVoyager
    from linkzapp.nucleo.eventos import Barramento
    from linkzapp.interface.janela import JanelaPrincipal

    barramento = Barramento()
    provedor = ProvedorVoyager(
        conta={"cookies": {}}, barramento=barramento, banco=None,
        pedir=lambda etapa, erro="": None)  # diálogo de cookies: em breve

    janela = JanelaPrincipal(provedor)
    barramento.definir_janela(janela)
    janela.Show()
    log.info("%s %s no ar", NOME, VERSAO)
    app.MainLoop()


if __name__ == "__main__":
    main()
