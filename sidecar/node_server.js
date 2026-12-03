// SPDX-License-Identifier: GPL-3.0-or-later
// Sidecar do LinkZapp: ponte HTTP <-> @florydev/linkedin-api-voyager.
// O Python (provedor Voyager) chama este servidor local; o Node fala com
// a Voyager (que só funciona server-side — o navegador bloqueia por CORS).
//
// Rotas (POST, JSON):
//   /sessao  {li_at, JSESSIONID}  -> configura a Voyager
//   /me                       -> perfil do logado
//   /feed  {limite, cursor}   -> posts do feed de notícias
//   /post  {urn}              -> um post
//   /inbox {limite}           -> conversas de mensagem direta
//   /mensagens {conversa, limite} -> mensagens da conversa
//   /enviar {conversa, texto} -> envia mensagem direta
//   /conexoes {limite}        -> conexões de 1º grau
//   /convites_recebidos       -> convites pendentes
//   /convites_enviados        -> convites enviados
//   /aceitar_convite {urn}    -> aceita convite
//   /convidar {perfil, mensagem} -> manda convite
//   /seguir {perfil} / /deixar_de_seguir {perfil}
//   /buscar_pessoas {texto, limite} -> busca
//   /buscar_empresas {texto, limite}
//   /perfil {alvo}            -> perfil completo (seções)
//   /reagir {urn, tipo}       -> reage a um post (experimental)
//   /comentar {urn, texto}    -> comenta (experimental)
//   /publicar {texto}         -> publica no feed (experimental)
//   /sse                      -> stream SSE do LinkedIn (GET, streaming)
//
// Porta: 8720 (só localhost).
const express = require("express");
const {
  Client,
  getMe,
  getUserMiniProfile,
  getPosts,
  getPostLinkedin,
  getUserPosts,
  getCommentsByPostUrl,
  organizeInbox,
  getMessagingInboxConversations,
  getMyConnections,
  receivedInvitation,
  sentInvitation,
  sendConnectionRequest,
  removeConnection,
  followProfile,
  unfollowProfile,
  getProfileConnections,
  getProfileFollowers,
  getProfileFollowing,
  searchPeople,
  getCompany,
  getLinkedinSkills,
  getLinkedinEducation,
  getLinkedinCertifications,
  getLinkedinProjects,
  getLinkedinLanguages,
  getLinkedinExperiences,
  getLinkedinExperiencesFlat,
  getLinkedinRecommendations,
  getProfileSectionAbout,
  linkedinSSE,
} = require("@florydev/linkedin-api-voyager");

const app = express();
app.use(express.json({ limit: "2mb" }));

let credenciais = null;

function exigirSessao(req, res) {
  if (!credenciais) {
    res.status(401).json({ erro: "sem cookies; envie /sessao primeiro" });
    return false;
  }
  return true;
}

function proteger(fn) {
  return async (req, res) => {
    if (!exigirSessao(req, res)) return;
    try {
      const dados = await fn(req.body || {});
      res.json(dados ?? { ok: true });
    } catch (e) {
      const msg = String(e && e.message ? e.message : e);
      const status = /401|expired|sess/i.test(msg) ? 401 : 502;
      res.status(status).json({ erro: msg });
    }
  };
}

// ------------------------------------------------ sessão
app.post("/sessao", async (req, res) => {
  const { li_at, JSESSIONID, cookies_extras } = req.body || {};
  if (!li_at || !JSESSIONID) {
    return res.status(400).json({ erro: "li_at e JSESSIONID obrigatórios" });
  }
  const api = Client({ li_at, JSESSIONID });
  credenciais = { li_at, JSESSIONID };

  // UA/x-li-track do Windows real (o default da lib é Mac — o LinkedIn
  // cruza UA×cookie e derruba sessão de UA diferente do login):
  api.defaults.headers["user-agent"] =
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 " +
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36";
  api.defaults.headers["x-li-track"] = JSON.stringify({
    clientVersion: "1.13.45589", mpVersion: "1.13.45589", osName: "web",
    timezoneOffset: 180, timezone: "America/Sao_Paulo",
    deviceFormFactor: "DESKTOP", mpName: "voyager-web",
    displayDensity: 1, displayWidth: 1536, displayHeight: 864 });

  // A Voyager embute um header `cookie` HARDCODE (cookies de outra sessão)
  // — com cookies reais de terceiros o LinkedIn responde 302 em rotas
  // sensíveis. Sobrescrever com os cookies REAIS quando o cliente os manda:
  if (cookies_extras && typeof cookies_extras === "string") {
    // só sobrescreve quando o cliente manda o cookie COMPLETO do navegador
    api.defaults.headers.cookie = cookies_extras;
  }

  try {
    const eu = await getMe();
    res.json({ ok: true, eu });
  } catch (e) {
    credenciais = null;
    const msg = String(e.message || e);
    if (msg.includes("302") || msg.toLowerCase().includes("auth")) {
      res.status(401).json({
        erro: "Sessão do LinkedIn inválida ou expirada. Exporte os cookies "
            + "de NOVO no navegador (F12 > Application > Cookies > "
            + "li_at e JSESSIONID) e cole aqui. Se acabou de exportar, o "
            + "LinkedIn pode ter derrubado a sessão por uso fora do "
            + "navegador — faça login de novo e exporte imediatamente." });
    } else {
      res.status(401).json({ erro: msg });
    }
  }
});

// ------------------------------------------------ perfil
app.post("/me", proteger(async () => await getMe()));

app.post("/perfil", proteger(async ({ alvo }) => {
  // perfil completo: mini + todas as seções que a Voyager expõe
  const [mini, experiencias, educacao, skills, certificacoes, projetos,
         linguas, recomendacoes, sobre] = await Promise.all([
    getUserMiniProfile(alvo),
    getLinkedinExperiences(alvo).catch(() => []),
    getLinkedinEducation(alvo).catch(() => []),
    getLinkedinSkills(alvo).catch(() => []),
    getLinkedinCertifications(alvo).catch(() => []),
    getLinkedinProjects(alvo).catch(() => []),
    getLinkedinLanguages(alvo).catch(() => []),
    getLinkedinRecommendations(alvo).catch(() => []),
    getProfileSectionAbout(alvo).catch(() => null),
  ]);
  return { mini, experiencias, educacao, skills, certificacoes, projetos,
           linguas, recomendacoes, sobre };
}));

// ------------------------------------------------ feed
app.post("/feed", proteger(async ({ limite = 30 }) => {
  // getPosts da Voyager: o feed de notícias do LinkedIn
  return await getPosts(limite);
}));

app.post("/post", proteger(async ({ urn }) => {
  return await getPostLinkedin(urn);
}));

app.post("/posts_de", proteger(async ({ alvo, limite = 20 }) => {
  return await getUserPosts(alvo, limite);
}));

app.post("/comentarios", proteger(async ({ url }) => {
  return await getCommentsByPostUrl(url);
}));

// ------------------------------------------------ mensagens
app.post("/inbox", proteger(async ({ limite = 30 }) => {
  const bruto = await getMessagingInboxConversations(limite);
  return organizeInbox(bruto);
}));

app.post("/mensagens", proteger(async ({ conversa, limite = 50 }) => {
  // a Voyager expõe a caixa de entrada; as mensagens de UMA conversa
  // usam o mesmo endpoint paginado pelo id da conversa
  const bruto = await getMessagingInboxConversations(limite, conversa);
  return bruto;
}));

app.post("/enviar", proteger(async ({ conversa, texto }) => {
  // a Voyager não exporta envio de mensagem direta ainda — o sidecar
  // usa a rota interna de mensagens do Voyager (POST /voyager/api/messenger)
  // com a sessão já configurada
  const { apiInstance } = require("@florydev/linkedin-api-voyager/dist/core/config");
  const corpo = {
    conversations: [conversa],
    eventCreate: { value: { "com.linkedin.voyager.messaging.create.MessageCreate":
      { body: texto, attachments: [] } } },
    dedupeKey: `linkzapp-${Date.now()}`,
  };
  const r = await apiInstance.post(
    "/voyager/api/voyagerMessagingDashMessengerActionCreate?action=create", corpo);
  return { ok: r.status === 200, status: r.status };
}));

// ------------------------------------------------ rede
app.post("/conexoes", proteger(async ({ limite = 100 }) => {
  return await getMyConnections(limite);
}));
app.post("/convites_recebidos", proteger(async () => await receivedInvitation()));
app.post("/convites_enviados", proteger(async () => await sentInvitation()));
app.post("/aceitar_convite", proteger(async ({ urn }) => {
  // aceitar convite: POST do relacionamento (a Voyager não exporta ainda)
  const { apiInstance } = require("@florydev/linkedin-api-voyager/dist/core/config");
  const r = await apiInstance.post("/voyager/api/relationships/invitations/accept", { invitationUrn: urn });
  return { ok: r.status === 200 };
}));
app.post("/convidar", proteger(async ({ perfil, mensagem = "" }) => {
  return await sendConnectionRequest({ profileId: perfil, message: mensagem });
}));
app.post("/remover_conexao", proteger(async ({ perfil }) => {
  return await removeConnection(perfil);
}));
app.post("/seguir", proteger(async ({ perfil }) => await followProfile(perfil)));
app.post("/deixar_de_seguir", proteger(async ({ perfil }) => await unfollowProfile(perfil)));
app.post("/conexoes_de", proteger(async ({ perfil, limite = 50 }) => {
  return await getProfileConnections(perfil, limite);
}));
app.post("/seguidores_de", proteger(async ({ perfil, limite = 50 }) => {
  return await getProfileFollowers(perfil, limite);
}));
app.post("/seguindo_de", proteger(async ({ perfil, limite = 50 }) => {
  return await getProfileFollowing(perfil, limite);
}));

// ------------------------------------------------ busca
app.post("/buscar_pessoas", proteger(async ({ texto, limite = 20 }) => {
  return await searchPeople(texto, limite);
}));
app.post("/buscar_empresas", proteger(async ({ texto, limite = 20 }) => {
  return await getCompany(texto);
}));

// ------------------------------------------------ reações (experimentais)
app.post("/reagir", proteger(async ({ urn, tipo = "LIKE" }) => {
  const { apiInstance } = require("@florydev/linkedin-api-voyager/dist/core/config");
  const corpo = {
    reactionType: tipo,
    objectUrn: urn,
  };
  const r = await apiInstance.post("/voyager/api/social/actions/reactions", corpo);
  return { ok: r.status === 201 || r.status === 200 };
}));

app.post("/comentar", proteger(async ({ urn, texto }) => {
  const { apiInstance } = require("@florydev/linkedin-api-voyager/dist/core/config");
  const r = await apiInstance.post("/voyager/api/social/actions/comments", {
    objectUrn: urn, comment: { text: texto },
  });
  return { ok: r.status === 201 || r.status === 200 };
}));

app.post("/publicar", proteger(async ({ texto, visibilidade = "PUBLIC" }) => {
  const { apiInstance } = require("@florydev/linkedin-api-voyager/dist/core/config");
  const autor = (await getMe()).entityUrn || (await getMe()).id;
  const corpo = {
    author: autor.startsWith("urn:") ? autor : `urn:li:person:${autor}`,
    commentary: texto,
    visibility: visibilidade,
    distribution: { feedDistribution: "MAIN_FEED", targetEntities: [],
                    thirdPartyDistributionChannels: [] },
    lifecycleState: "PUBLISHED",
    isReshareDisabledByAuthor: false,
  };
  const r = await apiInstance.post(
    "/voyager/api/contentcreation/normShares", corpo);
  return { ok: r.status === 201 || r.status === 200, urn: r.headers["x-restli-id"] };
}));

// ------------------------------------------------ tempo real (SSE)
app.get("/sse", (req, res) => {
  res.setHeader("Content-Type", "text/event-stream");
  res.setHeader("Cache-Control", "no-cache");
  res.setHeader("Connection", "keep-alive");
  res.flushHeaders();

  const parar = linkedinSSE(
    ["conversationsBroadcast", "messengerNewMessage", "notifications"],
    (evento) => {
      res.write(`data: ${JSON.stringify(evento)}\n\n`);
    });

  req.on("close", () => {
    try { parar && parar(); } catch (_) {}
  });
});

app.get("/saudacao", (_req, res) => res.json({ app: "linkzapp-sidecar", ok: true }));

const PORTA = 8720;
app.listen(PORTA, "127.0.0.1", () => {
  console.log(`[linkzapp-sidecar] no ar em http://127.0.0.1:${PORTA}`);
});
