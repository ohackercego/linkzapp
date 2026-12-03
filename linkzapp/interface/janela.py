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
        self.item_conectar = m_conta.Append(wx.ID_ANY, "&Conectar...\tCtrl+C",
                       "Abre o Chrome do LinkZapp e conecta a tua conta")
        self.Bind(wx.EVT_MENU, self._conectar, self.item_conectar)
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

    # ------------------------------------------------ conexão
    def _conectar(self, evento):
        """Abre o Chrome dedicado do LinkZapp e espera o login do usuário.
        O LinkedIn derruba sessões usadas fora de navegador real — a sessão
        aqui é a do próprio Chrome (login normal, uma única vez)."""
        import threading
        import requests

        self.fala.falar("Conectando. Uma janela do Chrome vai abrir. "
                        "Se pedir, faça o login do LinkedIn dentro dela.")
        self.barra.SetStatusText("Conectando — abre e loga no Chrome que abriu...")

        resultado = {}

        def trabalho():
            try:
                # 1) o sidecar abre o Chrome dedicado e valida a sessão:
                r = requests.post("http://127.0.0.1:8720/sessao",
                                  json={}, timeout=240)
                resultado["status"] = r.status_code
                resultado["dados"] = r.json()
            except Exception as e:
                resultado["erro"] = str(e)

        t = threading.Thread(target=trabalho, daemon=True)
        t.start()

        # diálogo de espera (o usuário loga no Chrome enquanto isso)
        dialogo = wx.ProgressDialog("Conectar ao LinkedIn",
            "Uma janela do Chrome abriu.\n\n"
            "1. Faça o login do LinkedIn dentro dela (se pedir).\n"
            "2. Quando o feed carregar, o LinkZapp conecta sozinho.\n\n"
            "Esperando o login...",
            maximum=100, parent=self,
            style=wx.PD_CAN_ABORT | wx.PD_APP_MODAL | wx.PD_SMOOTH)
        passo = 0
        while t.is_alive():
            passo = (passo + 2) % 100
            wx.MilliSleep(300)
            _, seguiu = dialogo.Update(passo)
            if not seguiu:
                break
        dialogo.Destroy()

        if resultado.get("status") == 200:
            eu = resultado["dados"].get("eu", {})
            nome = eu.get("fullName") or eu.get("firstName") or "conta"
            self.barra.SetStatusText(f"Conectado: {nome}")
            self.fala.falar(f"Conectado ao LinkedIn como {nome}. "
                            "Feed, mensagens, rede, busca e perfil prontos.")
        else:
            erro = (resultado.get("dados") or {}).get("erro",
                    resultado.get("erro", "falha desconhecida"))
            self.barra.SetStatusText("Não conectou — vê a janela do Chrome")
            self.fala.falar("Não conectei. Vê a janela do Chrome.")
            wx.MessageBox(f"Não conectei ao LinkedIn:\n\n{erro}",
                          "Conexão", wx.ICON_WARNING)

    def _sobre(self, evento):
        wx.MessageBox(
            f"{NOME} {VERSAO}\n\nCliente não oficial do LinkedIn para "
            "Windows, feito para leitores de tela.\nInterface e acessibilidade "
            "herdadas do TeleZapp (GPL-3.0) de Fábio Scheffer Moraes.\n\n"
            "Aviso: não é produto do LinkedIn; uso por sua conta e risco.",
            "Sobre o LinkZapp", wx.ICON_INFORMATION)
