// SPDX-License-Identifier: GPL-3.0-or-later
// Sidecar do LinkZapp v2: ponte HTTP -> CDP (Chrome real do usuario).
// O LinkedIn derruba sessoes usadas fora do navegador real: chamando
// fetch() DENTRO de uma aba do linkedin.com aberta pelo Chrome do
// usuario, cada chamada sai identica as do site.
const express = require("express");
const { chromium } = require("playwright-core");
const os = require("os");
const path = require("path");
const fs = require("fs");

const app = express();
app.use(express.json({ limit: "2mb" }));

const PORTA = 8720;
const PORTA_CDP = 9223;
// PERFIL: dedicado do LinkZapp (CDP é bloqueado pelo Chrome 136+ no
// perfil padrão). O usuário loga no LinkedIn UMA VEZ nesse perfil; a
// sessão persiste entre execuções. Sobreponível com LINKZAPP_PERFIL.
const PERFIL = process.env.LINKZAPP_PERFIL
  ? path.resolve(process.env.LINKZAPP_PERFIL)
  : path.join(process.env.LOCALAPPDATA || "", "LinkZapp", "chrome-profile");
const CDP = `http://127.0.0.1:${PORTA_CDP}`;

let navegador = null, contexto = null, pagina_li = null;
let estado = { modo: "", conectado: false, conta: null };

function log(...a) { console.log("[linkzapp-sidecar]", ...a); }

async function anexar_ou_abrir_chrome() {
  const chromeExe = [
    "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",
    "C:\\Program Files (x86)\\Google\\Chrome\\Application\\chrome.exe",
    path.join(process.env.LOCALAPPDATA || "", "Google", "Chrome", "Application", "chrome.exe"),
  ].find(p => fs.existsSync(p));
  if (!chromeExe) throw new Error("Google Chrome nao encontrado");
  fs.mkdirSync(PERFIL, { recursive: true });
  log("abrindo Chrome na porta", PORTA_CDP, "perfil", PERFIL);
  const { spawn } = require("child_process");
  spawn(chromeExe, [
    `--remote-debugging-port=${PORTA_CDP}`,
    `--user-data-dir=${PERFIL}`,
    "--no-first-run", "--no-default-browser-check",
    "--window-size=1200,800",
    "https://www.linkedin.com/feed/",
  ], { stdio: "ignore", detached: false });
  for (let i = 0; i < 60; i++) {
    await new Promise(r => setTimeout(r, 500));
    try { const r = await fetch(`${CDP}/json/version`); if (r.ok) break; } catch (_) {}
  }
  navegador = await chromium.connectOverCDP(CDP);
  contexto = navegador.contexts()[0] || await navegador.newContext();
  pagina_li = contexto.pages().find(p => p.url().includes("linkedin.com"));
  if (!pagina_li) {
    // não há aba do LinkedIn: abrir UMA (primeira execução)
    pagina_li = await contexto.newPage();
    await pagina_li.goto("https://www.linkedin.com/feed/",
      { waitUntil: "domcontentloaded", timeout: 60000 }).catch(() => {});
  }
  // JÁ há aba do LinkedIn: NÃO re-navegar (cada goto é request que o
  // LinkedIn conta e transforma em 429)
  estado.modo = "chrome-dedicado";
  return pagina_li;
}

async function garantir_pagina() {
  if (!pagina_li || pagina_li.isClosed()) pagina_li = await anexar_ou_abrir_chrome();
  if (!pagina_li.url().includes("linkedin.com")) {
    try {
      await pagina_li.goto("https://www.linkedin.com/feed/",
        { waitUntil: "domcontentloaded", timeout: 60000 });
    } catch (e) {
      // ERR_HTTP_RESPONSE_CODE_FAILURE etc.: a página está num estado
      // ruim mas os COOKIES do contexto continuam válidos — segue
      log("goto falhou (cookies ainda valem):", String(e.message).slice(0, 80));
    }
  }
  return pagina_li;
}

async function cookies_do_navegador() {
  const page = await garantir_pagina();
  const ctx = page.context();
  const cookies = await ctx.cookies("https://www.linkedin.com");
  return cookies.map(c => {
    // o LinkedIn espera o JSESSIONID no formato exato do navegador
    // ("ajax:123..." com aspas); o playwright devolve o valor sem aspas
    const valor = c.name === "JSESSIONID" && !c.value.startsWith('"')
      ? `"${c.value}"` : c.value;
    return `${c.name}=${valor}`;
  }).join("; ");
}

async function voyager(metodo, caminho, corpo) {
  // O HTTP client DO NAVEGADOR (context.request): usa o cookie jar vivo
  // do Chrome, o TLS/fingerprint do Chromium — indistinguível do site.
  const page = await garantir_pagina();
  const cookies_li = await page.context().cookies("https://www.linkedin.com");
  const js = cookies_li.find(c => c.name === "JSESSIONID");
  const csrf = js?.value || "";
  // O fetch ORIGINAL da página (antes do wrapper do site): recriar um
  // iframe same-origin? NÃO. Usar o XHR direto SEM headers custom que
  // forçam preflight: o csrf-token via header É custom... o site manda
  // csrf-token no header mesmo (fetchWrapper). O XHR quebrou por CSP?
  // Testar os DOIS transportes: window.fetch (com wrapper, que o site
  // usa) SEM headers custom (o wrapper adiciona csrf automaticamente):
  const resultado = await page.evaluate(async ({ metodo, caminho, corpo }) => {
    // XHR com os MESMOS headers que o site manda nas XHR do voyager
    // (o fetch do site é interceptado pelo wrapper dele e falha para
    // chamadas avaliadas externamente — o XHR escapa do wrapper):
    return await new Promise((resolver) => {
      const xhr = new XMLHttpRequest();
      xhr.open(metodo, `https://www.linkedin.com/voyager/api/${caminho}`, true);
      xhr.withCredentials = true;
      xhr.setRequestHeader("accept",
        "application/vnd.linkedin.normalized+json+2.1");
      xhr.setRequestHeader("x-restli-protocol-version", "2.0.0");
      xhr.setRequestHeader("x-li-lang", "pt_BR");
      xhr.setRequestHeader("x-li-track", JSON.stringify({
        clientVersion: "1.13.45589", mpVersion: "1.13.45589", osName: "web",
        timezoneOffset: 180, timezone: "America/Sao_Paulo",
        deviceFormFactor: "DESKTOP", mpName: "voyager-web",
        displayDensity: 1, displayWidth: 1536, displayHeight: 864 }));
      if (corpo !== undefined) {
        xhr.setRequestHeader("content-type", "application/json");
      }
      xhr.onload = () => {
        let dados = null;
        try { dados = JSON.parse(xhr.responseText); } catch (_) { dados = xhr.responseText; }
        resolver({ status: xhr.status, dados });
      };
      xhr.onerror = () => resolver({ status: 0, dados: { erro: "XHR falhou" } });
      xhr.ontimeout = () => resolver({ status: 0, dados: { erro: "XHR timeout" } });
      xhr.send(corpo !== undefined ? JSON.stringify(corpo) : null);
    });
  }, { metodo, caminho, corpo });
  if (resultado.status === 302 || resultado.status === 401 || resultado.status === 403) {
    const erro = new Error(`LinkedIn recusou (${resultado.status}) — sessão pode estar deslogada`);
    erro.status = resultado.status;
    throw erro;
  }
  return resultado.dados;
}

async function voyager_dentro_da_pagina(metodo, caminho, corpo) {
  const page = await garantir_pagina();
  const resultado = await page.evaluate(async ({ metodo, caminho, corpo }) => {
    const csrf = (document.cookie.match(/JSESSIONID=([^;]+)/) || [])[1] || "";
    // XMLHttpRequest (o fetch do site é interceptado pelo wrapper dele e
    // falha para chamadas externas)
    return await new Promise((resolver) => {
      const xhr = new XMLHttpRequest();
      xhr.open(metodo, `https://www.linkedin.com/voyager/api/${caminho}`, true);
      xhr.withCredentials = true;
      xhr.setRequestHeader("accept", "application/vnd.linkedin.normalized+json+2.1");
      xhr.setRequestHeader("csrf-token", csrf);
      xhr.setRequestHeader("x-restli-protocol-version", "2.0.0");
      xhr.setRequestHeader("x-li-lang", "pt_BR");
      xhr.setRequestHeader("x-li-track", JSON.stringify({ clientVersion: "1.13.45589", mpVersion: "1.13.45589", osName: "web", timezoneOffset: 180, timezone: "America/Sao_Paulo", deviceFormFactor: "DESKTOP", mpName: "voyager-web", displayDensity: 1, displayWidth: 1536, displayHeight: 864 }));
      if (corpo !== undefined) xhr.setRequestHeader("content-type", "application/json");
      xhr.onload = () => {
        let dados = null;
        try { dados = JSON.parse(xhr.responseText); } catch (_) { dados = xhr.responseText; }
        resolver({ status: xhr.status, dados });
      };
      xhr.onerror = () => resolver({ status: 0, dados: { erro: "XHR falhou (rede/CSP)" } });
      xhr.ontimeout = () => resolver({ status: 0, dados: { erro: "XHR timeout" } });
      xhr.send(corpo !== undefined ? JSON.stringify(corpo) : null);
    });
  }, { metodo, caminho, corpo });
  if (resultado.status === 302 || resultado.status === 401 || resultado.status === 403) {
    const erro = new Error(`LinkedIn recusou (${resultado.status}) — sessao do navegador pode estar deslogada`);
    erro.status = resultado.status;
    throw erro;
  }
  return resultado.dados;
}

function proteger(fn) {
  return async (req, res) => {
    try { const dados = await fn(req.body || {}); res.json(dados ?? { ok: true }); }
    catch (e) { res.status(e.status || 502).json({ erro: String(e.message || e) }); }
  };
}

app.get("/saudacao", (_req, res) => res.json({ app: "linkzapp-sidecar", versao: 2, modo: estado.modo, conectado: estado.conectado }));
app.get("/estado", (_req, res) => res.json(estado));

app.post("/limpar_cookies", async (_req, res) => {
  try {
    const page = await garantir_pagina();
    const cookies = await page.context().cookies("https://www.linkedin.com");
    for (const c of cookies) {
      await page.context().clearCookies({ name: c.name, domain: c.domain });
    }
    res.json({ ok: true, apagados: cookies.length });
  } catch (e) { res.status(502).json({ erro: String(e.message || e) }); }
});

app.post("/injetar_cookies", async (req, res) => {
  // cookies do arquivo netscape do usuário -> Chrome dedicado via CDP
  try {
    const { lista } = req.body || {};
    if (!Array.isArray(lista) || !lista.length) {
      return res.status(400).json({ erro: "lista de cookies vazia" });
    }
    const page = await garantir_pagina();
    const ctx = page.context();
    await ctx.addCookies(lista.map(c => ({
      name: c.name, value: c.value,
      domain: String(c.domain).replace(/^\./, ""),
      path: c.path || "/",
      secure: c.secure !== false,
      httpOnly: c.httpOnly === true,
      expires: c.expires && c.expires > 0 ? c.expires : -1,
    })));
    await page.reload({ waitUntil: "domcontentloaded", timeout: 60000 });
    res.json({ ok: true, injetados: lista.length });
  } catch (e) {
    res.status(502).json({ erro: String(e.message || e) });
  }
});

app.post("/debug_cookies", async (_req, res) => {
  try {
    const page = await garantir_pagina();
    const cookies = await page.context().cookies("https://www.linkedin.com");
    const js = cookies.find(c => c.name === "JSESSIONID");
    const liat = cookies.find(c => c.name === "li_at");
    res.json({
      js: js ? { value: js.value, domain: js.domain } : null,
      li_at: liat ? liat.value.slice(0, 20) + "..." : null,
      total: cookies.length,
    });
  } catch (e) { res.status(502).json({ erro: String(e.message || e) }); }
});

app.post("/navegar", async (req, res) => {
  try {
    const { url } = req.body || {};
    const page = await garantir_pagina();
    await page.goto(url, { waitUntil: "domcontentloaded", timeout: 60000 });
    const texto = await page.evaluate(() => document.body.innerText);
    res.json({ url: page.url(), texto: texto.slice(0, 500000) });
  } catch (e) { res.status(502).json({ erro: String(e.message || e) }); }
});

app.post("/capturar_feed", async (req, res) => {
  // escuta as respostas do feed na página por N segundos (o site carrega
  // o feed e nós capturamos as URLs reais com queryId):
  try {
    const limite = (req.body || {}).segundos || 15;
    const page = await garantir_pagina();
    const urls = [];
    const listener = (resposta) => {
      const u = resposta.url();
      if (u.includes("/graphql") || (u.includes("/feed") && u.includes("voyager"))) {
        urls.push(u);
      }
    };
    page.on("response", listener);
    await page.reload({ waitUntil: "domcontentloaded", timeout: 60000 }).catch(() => {});
    await page.waitForTimeout(limite * 1000);
    page.off("response", listener);
    res.json({ total: urls.length, urls: urls.slice(0, 10) });
  } catch (e) { res.status(502).json({ erro: String(e.message || e) }); }
});

app.post("/html_main", async (_req, res) => {
  try {
    const page = await garantir_pagina();
    const html = await page.evaluate(() => {
      const main = document.querySelector("main") || document.body;
      return main.innerHTML.slice(0, 400000);
    });
    res.json({ html });
  } catch (e) { res.status(502).json({ erro: String(e.message || e) }); }
});

app.post("/tela", async (_req, res) => {
  try {
    const page = await garantir_pagina();
    const titulo = await page.title();
    const url = page.url();
    const corpo = await page.evaluate(() => document.body.innerText.slice(0, 400));
    res.json({ titulo, url, corpo });
  } catch (e) { res.status(502).json({ erro: String(e.message || e) }); }
});

app.post("/sessao", async (_req, res) => {
  try {
    // MESMO caminho do /tela (que funciona estável): garantir_pagina
    // reusa a aba viva em vez de re-anexar o navegador (re-anexar criava
    // um novo handler e a detecção rodava sobre a página em recarga):
    const page = await garantir_pagina();
    await page.waitForTimeout(800);
    const logado = await page.evaluate(() => {
      const wall = document.querySelector(".sign-in-form-container, .authwall, #session_key, .login-form");
      if (wall) return false;
      return /Feed \| LinkedIn|Início/.test(document.title + " " + document.body.innerText.slice(0, 500));
    });
    if (!logado) return res.status(401).json({ erro: "O Chrome do LinkZapp nao esta logado no LinkedIn. Faca login na janela do Chrome que abriu e clique Conectar de novo." });
    // o /me da API responde 403 para XHR avaliadas; o NOME já está no DOM
    // do feed (barra lateral) — usar o DOM como fonte do "eu":
    let eu = {};
    try {
      eu = await page.evaluate(() => {
        const texto = document.body.innerText;
        // o nome aparece após o bloco "Anunciar\n\n":
        const m = texto.match(/Anunciar\s*\n\s*\n([^\n]+)\n([^\n]+)/);
        if (!m) return {};
        return { fullName: m[1].trim(), headline: m[2].trim() };
      });
    } catch (_) {}
    estado.conectado = true;
    estado.conta = eu?.fullName || "conta";
    res.json({ ok: true, eu });
  } catch (e) { res.status(502).json({ erro: String(e.message || e) }); }
});

app.post("/me", proteger(async () => await voyager("GET", "me")));

app.post("/perfil", proteger(async ({ alvo }) => {
  const enc = encodeURIComponent(alvo);
  const mini = await voyager("GET", `identity/dash/profiles?q=memberIdentity&memberIdentity=${enc}&decorationId=com.linkedin.voyager.dash.deco.identity.profile.WebTopCardCore-6`);
  async function secao(tipo) {
    try { return await voyager("GET", `identity/dash/profiles?q=memberIdentity&memberIdentity=${enc}&sections=${tipo}`); }
    catch (_) { return null; }
  }
  const [posicoes, educacao, skills, certificacoes, projetos, linguas, recomendacoes, sobre] = await Promise.all([
    secao("positionGroups"), secao("educations"), secao("skills"),
    secao("certifications"), secao("projects"), secao("languages"),
    secao("recommendations"), secao("about"),
  ]);
  return { mini, posicoes, educacao, skills, certificacoes, projetos, linguas, recomendacoes, sobre };
}));

// ------------------------------------------------ FEED DE NOTÍCIAS
// O feed da home usa GraphQL com queryId que muda por versão do site.
// Técnica robusta: escutar as respostas do feed enquanto a página carrega
// e guardar o queryId/variables reais; depois reusar na paginação.
let feed_rota = null;   // {queryId, variables_base} capturadas do site

function escutar_feed(page) {
  page.on("response", async (resposta) => {
    const url = resposta.url();
    if (!url.includes("/graphql") || !url.includes("MainFeed")) return;
    try {
      const u = new URL(url);
      const queryId = u.searchParams.get("queryId");
      if (queryId && (!feed_rota || feed_rota.queryId !== queryId)) {
        feed_rota = { queryId, url_base: url.split("?")[0] };
        log("rota do feed capturada:", queryId);
      }
    } catch (_) {}
  });
}

let feed_cache = { quando: 0, dados: null };
app.post("/feed", proteger(async ({ limite = 20 }) => {
  // cache de 60s: F5 repetido não toca no LinkedIn
  if (feed_cache.dados && Date.now() - feed_cache.quando < 60000) {
    return feed_cache.dados;
  }
  const page = await garantir_pagina();
  // NÃO navegar se já está no feed (cada goto é um request que o
  // LinkedIn conta — F5 repetido = 429):
  if (!page.url().includes("linkedin.com/feed/")) {
    await page.goto("https://www.linkedin.com/feed/",
      { waitUntil: "domcontentloaded", timeout: 60000 }).catch(() => {});
    await page.waitForTimeout(2500);
  }
  // rolar para carregar os primeiros posts (lazy):
  await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight * 0.5));
  await page.waitForTimeout(1200);

  // O LinkedIn 2026 usa classes ofuscadas (ifx*). Os posts são os blocos
  // com <p><span> de texto longo — extrair pelo texto e estrutura:
  const posts = await page.evaluate((limite) => {
    const saida = [];
    const vistos = new Set();
    // todo <p> com <span> grande é candidato (post ou headline de autor)
    for (const p of document.querySelectorAll("p")) {
      if (saida.length >= limite) break;
      const span = p.querySelector("span");
      if (!span) continue;
      const texto = (span.innerText || "").trim();
      if (texto.length < 45) continue;
      // o bloco do post = ancestral comum de tamanho razoável:
      let bloco = p.closest("div");
      for (let k = 0; k < 6 && bloco; k++) {
        if ((bloco.innerText || "").length > 250) break;
        bloco = bloco.parentElement;
      }
      if (!bloco) continue;
      const completo = (bloco.innerText || "").trim();
      if (completo.length < 80 || vistos.has(completo.slice(0, 120))) continue;
      vistos.add(completo.slice(0, 120));
      // autor = primeira linha do bloco (ou a headline <p> anterior):
      const linhas = completo.split("\n").filter(l => l.trim());
      saida.push({
        autor: linhas[0] || "",
        tempo: linhas[1] && /h|m|d|sem/.test(linhas[1]) ? linhas[1] : "",
        texto: texto.slice(0, 600),
        completo: completo.slice(0, 1000),
      });
    }
    return saida;
  }, limite);
  feed_cache = { quando: Date.now(), dados: { total: posts.length, posts } };
  return feed_cache.dados;
}));

// parser do feed -> lista de posts limpa (autor, texto, tempo, reações)
app.post("/feed_limpo", proteger(async ({ limite = 20 }) => {
  const bruto = await (async () => {
    const req = { body: { limite } };
    let capturado;
    // reuso interno da rota /feed:
    const page = await garantir_pagina();
    if (!feed_rota) throw new Error("rota do feed não capturada");
    const resultado = await page.evaluate(async ({ rota, limite }) => {
      const u = new URL(rota.url_base);
      const variables = `(start:0,count:${limite},includeLongTermHistory:true)`;
      const url = `${u.origin}${u.pathname}?variables=${encodeURIComponent(variables)}&queryId=${rota.queryId}`;
      const csrf = (document.cookie.match(/JSESSIONID=([^;]+)/) || [])[1] || "";
      const r = await fetch(url, { credentials: "include",
        headers: { "accept": "application/vnd.linkedin.normalized+json+2.1",
                   "csrf-token": csrf,
                   "x-restli-protocol-version": "2.0.0" } });
      return { status: r.status, texto: await r.text() };
    }, { rota: feed_rota, limite });
    if (resultado.status !== 200) throw new Error(`feed ${resultado.status}`);
    return JSON.parse(resultado.texto);
  })();

  // parse do normalized-json do LinkedIn:
  const posts = [];
  const included = bruto.included || [];
  for (const item of included) {
    const tipo = item.$type || "";
    if (tipo.includes("FeedUpdate") || tipo.includes("MainFeedUpdate")) {
      posts.push(item);
    }
  }
  return { total: posts.length, posts };
}));

app.post("/posts_de", proteger(async ({ alvo, limite = 20 }) => {
  return await voyager("GET", `graphql?variables=(profileUrn:urn%3Ali%3Afsd_profile%3A${alvo},count:${limite},start:0)&queryId=voyagerFeedDashProfileUpdates.4af00b28d60ed0f1488018948daad822`);
}));

app.post("/post", proteger(async ({ url }) => {
  const m = String(url).match(/activity-(\d+)/);
  if (!m) throw new Error("URL sem activity-id");
  return await voyager("GET", `feed/updates/${m[1]}`);
}));

app.post("/comentarios", proteger(async ({ url }) => {
  const m = String(url).match(/activity-(\d+)/);
  if (!m) throw new Error("URL sem activity-id");
  return await voyager("GET", `socialActions/urn:li:activity:${m[1]}/comments?count=20`);
}));

app.post("/inbox", proteger(async ({ limite = 30 }) => {
  return await voyager("GET", `voyagerMessagingDashMessengerConversations?start=0&count=${limite}`);
}));

app.post("/mensagens", proteger(async ({ conversa, limite = 50 }) => {
  return await voyager("GET", `voyagerMessagingDashMessengerMessages?conversationUrn=${encodeURIComponent(conversa)}&start=0&count=${limite}`);
}));

app.post("/enviar", proteger(async ({ conversa, texto }) => {
  return await voyager("POST", "voyagerMessagingDashMessengerActionCreate?action=create", {
    conversations: [conversa],
    eventCreate: { value: { "com.linkedin.voyager.messaging.create.MessageCreate": { body: texto, attachments: [] } } },
    dedupeKey: `linkzapp-${Date.now()}`,
  });
}));

app.post("/conexoes", proteger(async ({ limite = 100 }) => {
  return await voyager("GET", `relationships/dash/connections?start=0&count=${limite}`);
}));
app.post("/convites_recebidos", proteger(async () => {
  return await voyager("GET", "relationships/invitations?q=receivedInvitation&state=PENDING");
}));
app.post("/convites_enviados", proteger(async () => {
  return await voyager("GET", "relationships/invitations?q=sentInvitation&state=SENT");
}));
app.post("/aceitar_convite", proteger(async ({ urn }) => {
  return await voyager("POST", "relationships/invitations?action=accept", { invitationUrns: [urn] });
}));
app.post("/convidar", proteger(async ({ perfil, mensagem = "" }) => {
  return await voyager("POST", "relationships/invitations?action=create", {
    invitations: [{ memberUrn: `urn:li:member:${perfil}`, invitationType: "PROFILE", message: mensagem || undefined }] });
}));
app.post("/seguir", proteger(async ({ perfil }) => {
  return await voyager("POST", "socialActions/urn:li:member:" + perfil + "/actions?action=follow", { actor: `urn:li:person:${perfil}` });
}));
app.post("/deixar_de_seguir", proteger(async ({ perfil }) => {
  return await voyager("POST", "feed/dash/followingStates/urn:li:fsd_followingState:" + perfil, { followingState: "UNFOLLOWED" });
}));

app.post("/buscar_pessoas", proteger(async ({ texto, limite = 20 }) => {
  return await voyager("GET", `search/dash/clusters?origin=GLOBAL_SEARCH_HEADER&q=all&query=${encodeURIComponent(texto)}&start=0&count=${limite}`);
}));
app.post("/buscar_empresas", proteger(async ({ texto, limite = 20 }) => {
  return await voyager("GET", `search/dash/clusters?origin=GLOBAL_SEARCH_HEADER&q=companies&query=${encodeURIComponent(texto)}&start=0&count=${limite}`);
}));

app.post("/reagir", proteger(async ({ urn, tipo = "LIKE" }) => {
  return await voyager("POST", `socialActions/${urn}/reactions?action=create`, { reactionType: tipo });
}));
app.post("/comentar", proteger(async ({ urn, texto }) => {
  return await voyager("POST", `socialActions/${urn}/comments?action=create`, { comment: { text: texto } });
}));
app.post("/publicar", proteger(async ({ texto, visibilidade = "PUBLIC" }) => {
  const eu = await voyager("GET", "me");
  return await voyager("POST", "contentcreation/normShares", {
    author: eu?.id_urn, commentary: texto, visibility: visibilidade,
    distribution: { feedDistribution: "MAIN_FEED", targetEntities: [], thirdPartyDistributionChannels: [] },
    lifecycleState: "PUBLISHED", isReshareDisabledByAuthor: false,
  });
}));

app.listen(PORTA, "127.0.0.1", () => log(`no ar em http://127.0.0.1:${PORTA} (CDP ${PORTA_CDP})`));
