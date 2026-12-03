# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Juan Mathews Rebello Santos
"""Janela principal do LinkZapp: feed, mensagens, rede e busca REAL.

Espelha a janela.py do TeleZapp: wxPython com controles nativos, chamadas
ao sidecar em thread de fundo -> CallAfter, e a fala direta para avisos.
"""
import logging
import threading

import wx

from linkzapp import NOME, VERSAO
from linkzapp.acessibilidade.fala import Fala

log = logging.getLogger("linkzapp.janela")

SIDECAR = "http://127.0.0.1:8720"
ABAS = [("feed", "Feed de notícias"), ("mensagens", "Mensagens"),
        ("rede", "Rede"), ("busca", "Busca"), ("perfil", "Meu perfil")]


class JanelaPrincipal(wx.Frame):
    def __init__(self, provedor):
        super().__init__(None, title=f"{NOME} {VERSAO}", size=(1050, 680))
        self.provedor = provedor
        self.fala = Fala()

        painel = wx.Panel(self)
        raiz = wx.BoxSizer(wx.HORIZONTAL)
        self.abas = wx.ListBox(painel, choices=[nome for _, nome in ABAS])
        self.abas.SetSelection(0)
        self.abas.Bind(wx.EVT_LISTBOX, self._ao_trocar_aba)
        raiz.Add(self.abas, 0, wx.EXPAND | wx.ALL, 4)
        self.conteudo = wx.Simplebook(painel)
        raiz.Add(self.conteudo, 1, wx.EXPAND | wx.ALL, 4)
        self._abas_feitas = set()
        painel.SetSizer(raiz)

        self.barra = self.CreateStatusBar()
        self.barra.SetStatusText("Desconectado — Conta, Conectar")

        menu_barra = wx.MenuBar()
        m_conta = wx.Menu()
        item = m_conta.Append(wx.ID_ANY, "&Conectar...\tCtrl+C",
                              "Abre o Chrome do LinkZapp e conecta")
        self.Bind(wx.EVT_MENU, self._conectar, item)
        m_sair = m_conta.Append(wx.ID_EXIT, "Sai&r\tAlt+F4")
        self.Bind(wx.EVT_MENU, lambda e: self.Close(), m_sair)
        menu_barra.Append(m_conta, "&Conta")
        m_ajuda = wx.Menu()
        m_sobre = m_ajuda.Append(wx.ID_ABOUT, "&Sobre")
        self.Bind(wx.EVT_MENU, self._sobre, m_sobre)
        menu_barra.Append(m_ajuda, "A&juda")
        self.SetMenuBar(menu_barra)

        wx.CallAfter(self.fala.falar,
                     f"{NOME} aberto. Feed, mensagens, rede, busca e perfil. "
                     "Para conectar, menu Conta, Conectar.")

    def _sidecar(self, rota, corpo=None, ao_terminar=None):
        def trabalho():
            import requests
            try:
                r = requests.post(f"{SIDECAR}/{rota}", json=corpo or {}, timeout=240)
                dados, ok = r.json(), r.status_code == 200
            except Exception as e:
                ok, dados = False, {"erro": str(e)}
            if ao_terminar:
                wx.CallAfter(ao_terminar, ok, dados)
        threading.Thread(target=trabalho, daemon=True).start()

    def _ao_trocar_aba(self, evento):
        idx = self.abas.GetSelection()
        chave, nome = ABAS[idx]
        if chave not in self._abas_feitas:
            self._construir_aba(chave)
            self._abas_feitas.add(chave)
            wx.CallAfter(self._carregar_aba, chave)
        self.conteudo.SetSelection(idx)
        self.fala.falar(f"{nome}")

    def _carregar_aba(self, chave):
        if chave == "feed":
            self._atualizar_feed()

    def _construir_aba(self, chave):
        painel = wx.Panel(self.conteudo)
        sizer = wx.BoxSizer(wx.VERTICAL)
        if chave == "feed":
            linha = wx.BoxSizer(wx.HORIZONTAL)
            self.btn_feed = wx.Button(painel, label="Atualizar (F5)")
            self.btn_feed.Bind(wx.EVT_BUTTON, lambda e: self._atualizar_feed())
            linha.Add(self.btn_feed, 0, wx.ALL, 4)
            self.lbl_feed_status = wx.StaticText(painel, label="—")
            linha.Add(self.lbl_feed_status, 0, wx.ALIGN_CENTER | wx.ALL, 6)
            sizer.Add(linha, 0, wx.EXPAND)
            self.lista_feed = wx.ListCtrl(painel, style=wx.LC_REPORT)
            self.lista_feed.InsertColumn(0, "Autor", width=190)
            self.lista_feed.InsertColumn(1, "Tempo", width=110)
            self.lista_feed.InsertColumn(2, "Post", width=560)
            self.lista_feed.InsertColumn(3, "Reações", width=90)
            self.lista_feed.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self._ao_abrir_post)
            sizer.Add(self.lista_feed, 1, wx.EXPAND | wx.ALL, 4)
            self._posts_atuais = []
            self.lista_feed.SetAcceleratorTable(wx.AcceleratorTable([
                (wx.ACCEL_NORMAL, wx.WXK_F5, self.btn_feed.GetId())]))
        elif chave == "mensagens":
            linha = wx.BoxSizer(wx.HORIZONTAL)
            btn = wx.Button(painel, label="Atualizar inbox")
            btn.Bind(wx.EVT_BUTTON, lambda e: self._atualizar_inbox())
            linha.Add(btn, 0, wx.ALL, 4)
            self.lbl_msgs_status = wx.StaticText(painel, label="—")
            linha.Add(self.lbl_msgs_status, 0, wx.ALIGN_CENTER | wx.ALL, 6)
            sizer.Add(linha, 0, wx.EXPAND)
            self.lista_msgs = wx.ListCtrl(painel, style=wx.LC_REPORT)
            self.lista_msgs.InsertColumn(0, "Conversa", width=240)
            self.lista_msgs.InsertColumn(1, "Última mensagem", width=560)
            sizer.Add(self.lista_msgs, 1, wx.EXPAND | wx.ALL, 4)
        elif chave == "rede":
            linha = wx.BoxSizer(wx.HORIZONTAL)
            btn = wx.Button(painel, label="Minhas conexões")
            btn.Bind(wx.EVT_BUTTON, lambda e: self._atualizar_rede())
            linha.Add(btn, 0, wx.ALL, 4)
            self.lbl_rede_status = wx.StaticText(painel, label="—")
            linha.Add(self.lbl_rede_status, 0, wx.ALIGN_CENTER | wx.ALL, 6)
            sizer.Add(linha, 0, wx.EXPAND)
            self.lista_rede = wx.ListCtrl(painel, style=wx.LC_REPORT)
            self.lista_rede.InsertColumn(0, "Nome", width=260)
            self.lista_rede.InsertColumn(1, "Detalhe", width=560)
            sizer.Add(self.lista_rede, 1, wx.EXPAND | wx.ALL, 4)
        elif chave == "busca":
            linha = wx.BoxSizer(wx.HORIZONTAL)
            linha.Add(wx.StaticText(painel, label="Buscar pessoas:"), 0,
                      wx.ALIGN_CENTER | wx.ALL, 4)
            self.campo_busca = wx.TextCtrl(painel)
            linha.Add(self.campo_busca, 1, wx.EXPAND | wx.ALL, 4)
            btn = wx.Button(painel, label="Buscar")
            btn.Bind(wx.EVT_BUTTON, lambda e: self._buscar())
            linha.Add(btn, 0, wx.ALL, 4)
            sizer.Add(linha, 0, wx.EXPAND)
            self.lista_busca = wx.ListCtrl(painel, style=wx.LC_REPORT)
            self.lista_busca.InsertColumn(0, "Nome", width=260)
            self.lista_busca.InsertColumn(1, "Headline", width=560)
            sizer.Add(self.lista_busca, 1, wx.EXPAND | wx.ALL, 4)
        elif chave == "perfil":
            linha = wx.BoxSizer(wx.HORIZONTAL)
            btn = wx.Button(painel, label="Carregar meu perfil")
            btn.Bind(wx.EVT_BUTTON, lambda e: self._meu_perfil())
            linha.Add(btn, 0, wx.ALL, 4)
            self.lbl_perfil_status = wx.StaticText(painel, label="—")
            linha.Add(self.lbl_perfil_status, 0, wx.ALIGN_CENTER | wx.ALL, 6)
            sizer.Add(linha, 0, wx.EXPAND)
            self.txt_perfil = wx.TextCtrl(painel, style=wx.TE_MULTILINE | wx.TE_READONLY)
            sizer.Add(self.txt_perfil, 1, wx.EXPAND | wx.ALL, 4)
        painel.SetSizer(sizer)
        self.conteudo.AddPage(painel, chave)

    # ------------------------------ FEED
    def _atualizar_feed(self):
        self.lbl_feed_status.SetLabel("Carregando feed...")
        self.fala.falar("Carregando o feed")
        self._sidecar("feed", {"limite": 15}, self._feed_carregado)

    def _feed_carregado(self, ok, dados):
        if not ok:
            erro = dados.get("erro", "?") if isinstance(dados, dict) else str(dados)
            self.lbl_feed_status.SetLabel(f"Erro: {erro[:60]}")
            self.fala.falar(f"Erro ao carregar o feed. {erro[:80]}")
            return
        posts = dados.get("posts", [])
        self.lista_feed.DeleteAllItems()
        self._posts_atuais = posts
        for i, p in enumerate(posts):
            self.lista_feed.InsertItem(i, p.get("autor", "")[:180])
            self.lista_feed.SetItem(i, 1, p.get("tempo", "")[:90])
            resumo = (p.get("texto") or p.get("completo") or "").replace("\n", " ")
            self.lista_feed.SetItem(i, 2, resumo[:450])
            self.lista_feed.SetItem(i, 3, str(p.get("reacoes", ""))[:40])
        self.lbl_feed_status.SetLabel(f"{len(posts)} posts")
        self.fala.falar(f"Feed carregado. {len(posts)} posts. "
                        "Setas para navegar, Enter para ouvir o post.")
        self.lista_feed.SetFocus()

    def _ao_abrir_post(self, evento):
        i = evento.GetIndex()
        if 0 <= i < len(self._posts_atuais):
            p = self._posts_atuais[i]
            texto = (p.get("completo") or p.get("texto") or "")[:700]
            self.fala.falar(f"{p.get('autor', '')}. {texto}", interrupt=True)

    # ------------------------------ MENSAGENS
    def _atualizar_inbox(self):
        self.lbl_msgs_status.SetLabel("Carregando inbox...")
        self._sidecar("inbox", {"limite": 30}, self._inbox_carregado)

    def _inbox_carregado(self, ok, dados):
        if not ok:
            erro = dados.get("erro", "?") if isinstance(dados, dict) else str(dados)
            self.lbl_msgs_status.SetLabel(f"Erro: {erro[:60]}")
            self.fala.falar("Erro no inbox")
            return
        conversas = dados if isinstance(dados, list) else dados.get("conversas", [])
        self.lista_msgs.DeleteAllItems()
        for i, c in enumerate(conversas[:50]):
            nome = c.get("fullName") or c.get("identifier") or "?"
            ult = c.get("lastMessage") or {}
            ult_txt = ult.get("text", "") if isinstance(ult, dict) else str(ult)[:200]
            self.lista_msgs.InsertItem(i, str(nome)[:180])
            self.lista_msgs.SetItem(i, 1, str(ult_txt)[:400])
        self.lbl_msgs_status.SetLabel(f"{len(conversas)} conversas")
        self.fala.falar(f"{len(conversas)} conversas carregadas")

    # ------------------------------ REDE
    def _atualizar_rede(self):
        self.lbl_rede_status.SetLabel("Carregando conexões...")
        self._sidecar("conexoes", {"limite": 100}, self._rede_carregada)

    def _rede_carregada(self, ok, dados):
        if not ok:
            erro = dados.get("erro", "?") if isinstance(dados, dict) else str(dados)
            self.lbl_rede_status.SetLabel(f"Erro: {erro[:60]}")
            self.fala.falar("Erro nas conexões")
            return
        lista = dados if isinstance(dados, list) else dados.get("conexoes", [])
        self.lista_rede.DeleteAllItems()
        for i, c in enumerate(lista[:100]):
            nome = c.get("fullName") or c.get("name") or c.get("identifier") or "?"
            desc = c.get("headline") or c.get("occupation") or ""
            self.lista_rede.InsertItem(i, str(nome)[:180])
            self.lista_rede.SetItem(i, 1, str(desc)[:400])
        self.lbl_rede_status.SetLabel(f"{len(lista)} conexões")
        self.fala.falar(f"{len(lista)} conexões carregadas")

    # ------------------------------ BUSCA
    def _buscar(self):
        texto = self.campo_busca.GetValue().strip()
        if not texto:
            return
        self.fala.falar(f"Buscando {texto}")
        self._sidecar("buscar_pessoas", {"texto": texto, "limite": 20},
                      self._busca_carregada)

    def _busca_carregada(self, ok, dados):
        if not ok:
            erro = dados.get("erro", "?") if isinstance(dados, dict) else str(dados)
            self.fala.falar(f"Erro na busca. {erro[:80]}")
            return
        lista = dados if isinstance(dados, list) else dados.get("resultados", [])
        self.lista_busca.DeleteAllItems()
        for i, c in enumerate(lista[:20]):
            nome = c.get("fullName") or c.get("name") or "?"
            head = c.get("headline") or c.get("occupation") or ""
            self.lista_busca.InsertItem(i, str(nome)[:180])
            self.lista_busca.SetItem(i, 1, str(head)[:400])
        self.fala.falar(f"{len(lista)} resultados")

    # ------------------------------ PERFIL
    def _meu_perfil(self):
        self.lbl_perfil_status.SetLabel("Carregando perfil...")
        self._sidecar("perfil", {"alvo": "juan-mathews-rebello-santos-"},
                      self._perfil_carregado)

    def _perfil_carregado(self, ok, dados):
        if not ok:
            erro = dados.get("erro", "?") if isinstance(dados, dict) else str(dados)
            self.lbl_perfil_status.SetLabel(f"Erro: {erro[:60]}")
            self.fala.falar("Erro no perfil")
            return
        mini = dados.get("mini", {})
        linhas = [mini.get("fullName", ""), mini.get("headline", "")]
        exps = dados.get("experiencias") or []
        for e in exps[:5]:
            linhas.append(f"• {e}")
        self.txt_perfil.SetValue("\n".join(str(l) for l in linhas)[:4000])
        self.lbl_perfil_status.SetLabel("Perfil carregado")
        self.fala.falar(f"Perfil de {mini.get('fullName', 'você')} carregado")

    # ------------------------------ CONEXÃO
    def _conectar(self, evento):
        import requests as req_mod
        self.fala.falar("Conectando. Uma janela do Chrome vai abrir. "
                        "Se pedir, faça o login do LinkedIn dentro dela.")
        self.barra.SetStatusText("Conectando...")
        resultado = {}
        def trabalho():
            try:
                r = req_mod.post(f"{SIDECAR}/sessao", json={}, timeout=240)
                resultado["status"] = r.status_code
                resultado["dados"] = r.json()
            except Exception as e:
                resultado["erro"] = str(e)
        t = threading.Thread(target=trabalho, daemon=True)
        t.start()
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
            self.fala.falar(f"Conectado ao LinkedIn como {nome}.")
            if "feed" in self._abas_feitas:
                self._atualizar_feed()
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
            "Windows, feito para leitores de tela.\nInterface herdada do "
            "TeleZapp (GPL-3.0) de Fábio Scheffer Moraes.\n\n"
            "Aviso: não é produto do LinkedIn; use por sua conta e risco.",
            "Sobre o LinkZapp", wx.ICON_INFORMATION)
