# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Juan Mathews Rebello Santos
# Arquitetura derivada do TeleZapp (GPL-3.0-or-later) de Fábio Scheffer Moraes
"""O contrato do provedor LinkedIn (API Voyager não oficial).

Espelha o `provedores/base.py` do TeleZapp: a interface só conhece estes
métodos; o trabalho roda na thread do provedor e os resultados chegam como
eventos (nucleo.eventos). O LinkedIn não tem chamadas de voz nem mídia de
conversa no mesmo sentido — o que existe aqui: feed, mensagens, rede,
busca e perfil.
"""
import logging
import threading
import time
from abc import abstractmethod

log = logging.getLogger("linkzapp.provedor")


class ErroSessao(Exception):
    """Os cookies (li_at/JSESSIONID) expiraram: a pessoa precisa refazer o
    login no navegador e colar os cookies de novo."""


class ErroRede(Exception):
    """Falha de rede/rate limit do LinkedIn (HTTP 429/999)."""


class ProvedorLinkedIn:
    """Contrato do provedor LinkedIn no estilo TeleZapp.

    O provedor roda numa thread própria (com requests + SSE); a interface
    recebe eventos pelo barramento. Cada método tem um `evento_*` que o
    provedor publica quando o dado chega.
    """

    servico = "linkedin"
    # o LinkedIn não tem chamadas de voz no Voyager público
    suporta_chamadas = False
    suporta_chat_de_voz = False
    # o feed do LinkedIn é o "conversas" desta adaptação
    tem_feed = True
    # tempo real via SSE do Voyager
    suporta_tempo_real = True

    def __init__(self, conta, barramento, banco, pedir):
        self.conta = conta
        self.barramento = barramento
        self.banco = banco
        self.pedir = pedir          # pedir(etapa, erro) -> str | None
        self.sessao_ativa = False
        self._parar = threading.Event()

    # ------------------------------------------------ ciclo de vida
    @abstractmethod
    def iniciar(self):
        """Valida os cookies, conecta e abre o SSE do LinkedIn.
        Pede os cookies com self.pedir se a conta não os tem."""

    @abstractmethod
    def parar(self):
        """Fecha o SSE e encerra a thread."""

    # ------------------------------------------------ feed (o "conversas")
    @abstractmethod
    def carregar_feed(self, limite=30, cursor=""):
        """Busca o feed de notícias -> FeedCarregado(posts, proximo).
        `cursor`: paginação (o `proximo` de um FeedCarregado anterior)."""

    @abstractmethod
    def carregar_post(self, urn):
        """Detalhes de um post -> PostCarregado(post)."""

    def reagir(self, urn, tipo="LIKE"):
        """Reage a um post (LIKE, PRAISE, EMPATHY, INTEREST, APPRECIATION).
        O Voyager lê reações; reagir usa o endpoint social — pode falhar.
        True se aceito."""
        return False

    def comentar(self, urn, texto):
        """Comenta um post. True se aceito."""
        return False

    def publicar(self, texto, visibilidade="PUBLIC"):
        """Publica um post no feed (texto simples). -> PostPublicado."""
        raise NotImplementedError

    # ------------------------------------------------ mensagens
    @abstractmethod
    def carregar_conversas(self, limite=30):
        """Inbox do LinkedIn -> ConversasAtualizadas(conversas)."""

    @abstractmethod
    def carregar_mensagens(self, conversa_id, limite=50):
        """Mensagens de uma conversa -> MensagensCarregadas."""

    @abstractmethod
    def enviar_mensagem(self, conversa_id, texto):
        """Envia mensagem direta -> MensagemNova(enviada_daqui=True)."""

    # ------------------------------------------------ rede
    @abstractmethod
    def minhas_conexoes(self, limite=100, cursor=""):
        """Conexões de 1º grau -> ConexoesCarregadas."""

    def convites_recebidos(self):
        """Convites pendentes recebidos -> ConvitesCarregadas."""
        raise NotImplementedError

    def convites_enviados(self):
        """Convites enviados aguardando -> ConvitesCarregadas."""
        raise NotImplementedError

    def aceitar_convite(self, convite_urn):
        """Aceita um convite. True se aceito."""
        raise NotImplementedError

    def enviar_convite(self, perfil_id, mensagem=""):
        """Manda convite de conexão (com nota, se houver)."""
        raise NotImplementedError

    def seguir(self, perfil_id):
        """Segue um perfil. True se aceito."""
        raise NotImplementedError

    def deixar_de_seguir(self, perfil_id):
        raise NotImplementedError

    # ------------------------------------------------ busca
    @abstractmethod
    def buscar_pessoas(self, texto, limite=20, cursor=""):
        """Busca de pessoas -> BuscaCarregada(resultados, proximo)."""

    def buscar_empresas(self, texto, limite=20, cursor=""):
        raise NotImplementedError

    # ------------------------------------------------ perfil
    @abstractmethod
    def meu_perfil(self):
        """Perfil do usuário logado -> PerfilCarregado(perfil)."""

    @abstractmethod
    def perfil_de(self, slug_ou_id):
        """Perfil completo de alguém (experiências, educação, skills,
        certificações, projetos, línguas...) -> PerfilCarregado."""

    # ------------------------------------------------ tempo real (SSE)
    def conectar_sse(self, topicos=None):
        """Abre a conexão SSE do Voyager. Eventos viram
        MensagemNova / ConversasAtualizadas pelo barramento.
        Default: polling de inbox a cada N segundos."""
        return None
