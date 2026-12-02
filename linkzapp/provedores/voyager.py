# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Juan Mathews Rebello Santos
"""Provedor LinkedIn via API Voyager não oficial (@florydev/linkedin-api-voyager).

O pacote Voyager é TypeScript/Node — este provedor fala com ele por um
sidecar Node (sidecar/node_server.js) exposto como HTTP local, e o Python
consome via requests. (Mesmo padrão do TeleZapp com a DLL Go do neonize.)
"""
import json
import logging
import threading
import time

import requests

from linkzapp.provedores.base import ErroRede, ErroSessao, ProvedorLinkedIn

log = logging.getLogger("linkzapp.voyager")


class ProvedorVoyager(ProvedorLinkedIn):
    """Implementa o contrato com a Voyager via sidecar Node."""

    def __init__(self, conta, barramento, banco, pedir, sidecar="http://127.0.0.1:8720"):
        super().__init__(conta, barramento, banco, pedir)
        self.sidecar = sidecar
        self._sessao = requests.Session()

    # ------------------------------------------------ infraestrutura
    def _chamar(self, rota, **params):
        """Chama o sidecar Node (que fala com a Voyager). Levanta
        ErroSessao (cookies mortos) ou ErroRede (429/999/timeout)."""
        try:
            r = self._sessao.post(f"{self.sidecar}/{rota}",
                                  json=params, timeout=40)
        except requests.RequestException as e:
            raise ErroRede(f"sidecar não respondeu: {e}") from e
        if r.status_code == 401:
            raise ErroSessao("cookies do LinkedIn expirados")
        if r.status_code in (429, 999):
            raise ErroRede("LinkedIn limitou as chamadas; tente de novo em minutos")
        if r.status_code >= 400:
            raise ErroRede(f"erro {r.status_code} na rota {rota}")
        return r.json()

    def _validar_sessao(self):
        """getMe: se falhar com 401, o login está morto."""
        eu = self._chamar("me")
        if not eu.get("id"):
            raise ErroSessao("sessão inválida")
        return eu

    # ------------------------------------------------ ciclo de vida
    def iniciar(self):
        while not self._parar.is_set():
            cookies = self.conta.get("cookies") or {}
            if cookies.get("li_at"):
                break
            # pedir os cookies na thread do provedor (padrão TeleZapp)
            li_at = self.pedir("li_at")
            if not li_at:
                return
            jsessionid = self.pedir("jsessionid") or ""
            self.conta["cookies"] = {"li_at": li_at, "JSESSIONID": jsessionid}
            self.barramento.publicar("ContaAtualizada", conta=self.conta)
        try:
            eu = self._validar_sessao()
        except ErroSessao:
            li_at = self.pedir("li_at", erro="sessao_morta")
            if not li_at:
                return
            self.conta["cookies"] = {
                "li_at": li_at,
                "JSESSIONID": self.pedir("jsessionid") or "",
            }
            eu = self._validar_sessao()
        self.eu = eu
        self.sessao_ativa = True
        self.barramento.publicar("Conectado", servico=self.servico)
        # tempo real: SSE numa thread (fallback: polling do inbox)
        self._t_sse = threading.Thread(target=self._laço_sse, daemon=True,
                                       name="linkzapp-sse")
        self._t_sse.start()

    def parar(self):
        self._parar.set()
        self.sessao_ativa = False

    def _laço_sse(self):
        """Conecta no SSE do sidecar; se cair, reconecta com recuo."""
        recuo = 5
        while not self._parar.is_set():
            try:
                with self._sessao.get(f"{self.sidecar}/sse", stream=True,
                                      timeout=None) as r:
                    for linha in r.iter_lines(decode_unicode=True):
                        if self._parar.is_set():
                            return
                        if not linha or not linha.startswith("data: "):
                            continue
                        evento = json.loads(linha[6:])
                        self._evento_sse(evento)
                        recuo = 5
            except Exception as e:
                log.warning("SSE caiu (%s); reconecta em %ss", e, recuo)
                time.sleep(recuo)
                recuo = min(recuo * 2, 300)

    def _evento_sse(self, evento):
        """Traduz um evento do LinkedIn (SSE) para os eventos do LinkZapp."""
        tipo = evento.get("topic", "")
        if "conversations" in tipo or "messenger" in tipo:
            self.barramento.publicar("ConversasMudaram")
        elif "notification" in tipo:
            self.barramento.publicar("NotificacaoLinkedIn", evento=evento)

    # ------------------------------------------------ feed
    def carregar_feed(self, limite=30, cursor=""):
        dados = self._chamar("feed", limite=limite, cursor=cursor)
        return dados

    def carregar_post(self, urn):
        return self._chamar("post", urn=urn)

    def reagir(self, urn, tipo="LIKE"):
        try:
            r = self._chamar("reagir", urn=urn, tipo=tipo)
            return bool(r.get("ok"))
        except ErroRede:
            return False

    def comentar(self, urn, texto):
        try:
            r = self._chamar("comentar", urn=urn, texto=texto)
            return bool(r.get("ok"))
        except ErroRede:
            return False

    def publicar(self, texto, visibilidade="PUBLIC"):
        return self._chamar("publicar", texto=texto, visibilidade=visibilidade)

    # ------------------------------------------------ mensagens
    def carregar_conversas(self, limite=30):
        return self._chamar("inbox", limite=limite)

    def carregar_mensagens(self, conversa_id, limite=50):
        return self._chamar("mensagens", conversa=conversa_id, limite=limite)

    def enviar_mensagem(self, conversa_id, texto):
        return self._chamar("enviar", conversa=conversa_id, texto=texto)

    # ------------------------------------------------ rede
    def minhas_conexoes(self, limite=100, cursor=""):
        return self._chamar("conexoes", limite=limite, cursor=cursor)

    def convites_recebidos(self):
        return self._chamar("convites_recebidos")

    def convites_enviados(self):
        return self._chamar("convites_enviados")

    def aceitar_convite(self, convite_urn):
        return self._chamar("aceitar_convite", urn=convite_urn)

    def enviar_convite(self, perfil_id, mensagem=""):
        return self._chamar("convidar", perfil=perfil_id, mensagem=mensagem)

    def seguir(self, perfil_id):
        return self._chamar("seguir", perfil=perfil_id)

    def deixar_de_seguir(self, perfil_id):
        return self._chamar("deixar_de_seguir", perfil=perfil_id)

    # ------------------------------------------------ busca
    def buscar_pessoas(self, texto, limite=20, cursor=""):
        return self._chamar("buscar_pessoas", texto=texto, limite=limite,
                            cursor=cursor)

    def buscar_empresas(self, texto, limite=20, cursor=""):
        return self._chamar("buscar_empresas", texto=texto, limite=limite)

    # ------------------------------------------------ perfil
    def meu_perfil(self):
        return self._chamar("me")

    def perfil_de(self, slug_ou_id):
        return self._chamar("perfil", alvo=slug_ou_id)
