# LinkZapp

Cliente **não oficial** do LinkedIn para Windows, feito para **leitores de
tela** — interface e acessibilidade herdadas do
[TeleZapp](https://github.com/reffehcsoibaf/TeleZapp) (GPL-3.0), de Fábio
Scheffer Moraes, agora para o LinkedIn.

> **Estado:** começo do desenvolvimento (2026.12.2.0). O provedor fala com
> a API Voyager não oficial por um sidecar Node; a janela wx abre, troca as
> 5 abas e anuncia tudo por fala (NVDA/JAWS). Falta: diálogos de login,
> conteúdo das abas e empacotamento.

## Por que a Voyager (a comparação)

| | [@pipedream/linkedin](https://www.npmjs.com/package/@pipedream/linkedin) | [@robinpath/linkedin](https://www.npmjs.com/package/@robinpath/linkedin) | **@florydev/linkedin-api-voyager** ✅ |
|---|---|---|---|
| Tipo | Oficial REST v2 | Oficial REST v2 | Não-oficial (Voyager interno) |
| Login | App aprovado no LinkedIn Developer (revisão demorada) | Igual | **Cookies do navegador** (li_at/JSESSIONID) |
| Funções | 21 actions + 2 triggers | 20 funções | **~35 funções em 7 módulos** |
| Feed de notícias | ❌ (só publicar) | ❌ (só publicar) | ✅ **getPosts** |
| Mensagens/inbox | ❌ | ❌ | ✅ **inbox completo** |
| Rede (conexões/convites/seguir) | só connections | connections | ✅ conexões, convites recebidos/enviados, aceitar, seguir |
| Perfil completo | básico | básico | ✅ experiências, educação, skills, certificações, projetos, línguas, recomendações, sobre |
| Busca de pessoas | restrita | restrita | ✅ livre |
| Tempo real | polling | ❌ | ✅ **SSE nativo** |

**Veredito**: a Voyager é a mais completa e a única que permite um cliente
de verdade (ler o feed, mensagens, rede) sem aprovação do LinkedIn
Developer. As oficiais estão presas a publicação + organizações.

## Arquitetura (o padrão TeleZapp)

```
┌─────────────────────┐  eventos   ┌──────────────────────┐
│  interface (wx)     │◄───────────│  provedor (thread)   │
│  janela.py          │            │  voyager.py          │
│  fala NVDA/JAWS     │            └──────────┬───────────┘
└─────────────────────┘                       │ HTTP 127.0.0.1:8720
                                    ┌─────────▼───────────┐
                                    │ sidecar (Node)      │
                                    │ node_server.js      │
                                    └─────────┬───────────┘
                                    ┌─────────▼───────────┐
                                    │ @florydev/          │
                                    │ linkedin-api-voyager│
                                    └─────────────────────┘
```

- **Nada toca na janela da thread errada**: o provedor roda na thread dele
  e publica eventos (`nucleo/eventos.py`); a interface recebe via CallAfter.
- **Fala direta** (NVDA por DLL, JAWS por COM) para avisos — herdada do
  TeleZapp; os controles são todos nativos do Windows.
- **Sidecar obrigatório**: a Voyager só funciona server-side (CORS), então
  o Node local expõe as rotas HTTP na porta 8720, só localhost.

## O que o LinkZapp vai fazer (todas as funções da API)

- **Feed de notícias**: ler o feed, detalhes de post, posts de uma pessoa,
  comentários; reagir, comentar e publicar (experimental).
- **Mensagens**: inbox completo, conversas, enviar/receber direta.
- **Rede**: conexões, convites recebidos/enviados, aceitar convite, mandar
  convite com nota, seguir/deixar de seguir, remover conexão, conexões de
  outra pessoa.
- **Perfil**: o seu e o de qualquer um — experiências, educação, skills,
  certificações, projetos, línguas, recomendações, sobre, contato.
- **Busca**: pessoas e empresas.
- **Tempo real**: SSE do LinkedIn (novas mensagens, notificações) — sem
  polling.

## Rodar (desenvolvimento)

1. Node.js 18+ instalado.
2. `cd sidecar && npm install && node node_server.js`
3. `python -m venv .venv && .venv\Scripts\pip install requests wxPython accessible_output2`
4. `.venv\Scripts\python -m linkzapp`
5. Em Conta, Conectar: cole os cookies `li_at` e `JSESSIONID` do LinkedIn
   (F12 → Application → Cookies no navegador logado).

## Licença e aviso

GPL-3.0-or-later (herdada do TeleZapp). **Não é um produto do LinkedIn**;
usa endpoints internos não documentados que podem mudar a qualquer momento
e violam os Termos de Serviço do LinkedIn — use por sua conta e risco, de
preferência numa conta de teste. O registro do programa grava ações e
focos, nunca o conteúdo das mensagens (herdado do TeleZapp).
