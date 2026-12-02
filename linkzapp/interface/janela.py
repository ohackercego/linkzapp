# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Juan Mathews Rebello Santos
"""Janela principal do LinkZapp: feed, mensagens, rede e busca.

Espelha a janela.py do TeleZapp: wxPython com controles nativos (lidos
pelos leitores de tela sem gambiarra), conversa com o provedor só pelo
barramento de eventos, e a fala direta para avisos.
Estrutura: lista lateral (Feed | Mensagens | Rede | Busca | Perfil) +
área de conteúdo + barra de status.
"""
import logging

import wx

from linkzapp import NOME, VERSAO
from linkzapp.acessibilidade.fala import Fala

log = logging.getLogger("linkzapp.janela")

ABAS = [("feed", "Feed de notícias"), ("mensagens", "Mensagens"),
        ("rede", "Rede"), ("busca", "Busca"), ("perfil", "Meu perfil")]


class JanelaPrincipal(wx.Frame):
    def __init__(self, provedor):
        super().__init__(None, title=f"{NOME} {VERSAO}",
                         size=(1000, 640))
        self.provedor = provedor
        self.fala = Fala()

        painel = wx.Panel(self)
        raiz = wx.BoxSizer(wx.HORIZONTAL)

        # ── lista de abas (ListBook não; ListBox simples: o NVDA lê lista
        # nativa de primeira — lição do TeleZapp: controles nativos sempre)
        self.abas = wx.ListBox(painel, choices=[nome for _, nome in ABAS])
        self.abas.SetSelection(0)
        self.abas.Bind(wx.EVT_LISTBOX, self._ao_trocar_aba)
        raiz.Add(self.abas, 0, wx.EXPAND | wx.ALL, 4)

        # ── área de conteúdo (um painel por aba, criado sob demanda)
        self.conteudo = wx.Simplebook(painel)
        raiz.Add(self.conteudo, 1, wx.EXPAND | wx.ALL, 4)
        self._abas_feitas = set()

        painel.SetSizer(raiz)

        # ── barra de status (avisos não-falados, quando não há leitor)
        self.barra = self.CreateStatusBar()
        self.barra.SetStatusText("Desconectado — vá em Conta para conectar")

        # ── menu
        menu_barra = wx.MenuBar()
        m_conta = wx.Menu()
        m_conta.Append(wx.ID_ANY, "&Conectar...\tCtrl+C",
                       "Cola os cookies do LinkedIn e conecta")
        m_conta.AppendSeparator()
        m_sair = m_conta.Append(wx.ID_EXIT, "Sai&r\tAlt+F4")
        self.Bind(wx.EVT_MENU, lambda e: self.Close(), m_sair)
        menu_barra.Append(m_conta, "&Conta")

        m_ajuda = wx.Menu()
        m_sobre = m_ajuda.Append(wx.ID_ABOUT, "&Sobre")
        self.Bind(wx.EVT_MENU, self._sobre, m_sobre)
        menu_barra.Append(m_ajuda, "A&juda")
        self.SetMenuBar(menu_barra)

        # anuncia a janela ao abrir (o padrão do TeleZapp: fala direta)
        wx.CallAfter(self.fala.falar,
                     f"{NOME} aberto. Feed de notícias, mensagens, rede, "
                     "busca e perfil. Tab para navegar.")

    # ------------------------------------------------ abas
    def _ao_trocar_aba(self, evento):
        idx = self.abas.GetSelection()
        chave, nome = ABAS[idx]
        if chave not in self._abas_feitas:
            self._construir_aba(chave)
            self._abas_feitas.add(chave)
        self.conteudo.SetSelection(idx)
        self.fala.falar(f"{nome}")

    def _construir_aba(self, chave):
        painel = wx.Panel(self.conteudo)
        sizer = wx.BoxSizer(wx.VERTICAL)
        if chave == "feed":
            sizer.Add(wx.StaticText(painel, label="Feed de notícias"),
                      0, wx.ALL, 6)
            sizer.Add(wx.Button(painel, label="Atualizar (F5)"), 0, wx.ALL, 4)
        elif chave == "mensagens":
            sizer.Add(wx.StaticText(painel, label="Mensagens diretas"),
                      0, wx.ALL, 6)
        elif chave == "rede":
            sizer.Add(wx.StaticText(painel, label="Conexões e convites"),
                      0, wx.ALL, 6)
        elif chave == "busca":
            linha = wx.BoxSizer(wx.HORIZONTAL)
            linha.Add(wx.StaticText(painel, label="Buscar:"), 0, wx.ALIGN_CENTER | wx.ALL, 4)
            campo = wx.TextCtrl(painel)
            linha.Add(campo, 1, wx.EXPAND | wx.ALL, 4)
            linha.Add(wx.Button(painel, label="Buscar"), 0, wx.ALL, 4)
            sizer.Add(linha, 0, wx.EXPAND)
        elif chave == "perfil":
            sizer.Add(wx.StaticText(painel, label="Meu perfil"), 0, wx.ALL, 6)
        sizer.Add(wx.StaticText(
            painel, label="(construção em andamento — provedor já conecta)"),
            0, wx.ALL, 10)
        painel.SetSizer(sizer)
        self.conteudo.AddPage(painel, chave)

    # ------------------------------------------------ misc
    def _sobre(self, evento):
        wx.MessageBox(
            f"{NOME} {VERSAO}\n\nCliente não oficial do LinkedIn para "
            "Windows, feito para leitores de tela.\nInterface e acessibilidade "
            "herdadas do TeleZapp (GPL-3.0) de Fábio Scheffer Moraes.\n\n"
            "Aviso: não é produto do LinkedIn; uso por sua conta e risco.",
            "Sobre o LinkZapp", wx.ICON_INFORMATION)
