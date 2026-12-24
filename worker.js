// Bot de promocoes no Cloudflare Workers: o Telegram chama este endereco a cada mensagem.
const AJUDA =
  "Me mande só o link da oferta que eu busco o nome e o preço:\n\nhttps://meli.la/xxxx\n\n" +
  "Pode mandar vários links na mesma mensagem, um por linha.\n\n" +
  "Se quiser escrever você mesmo, mande assim (pode anexar a foto):\n\n" +
  "Nome do produto\n299,90\n189,90\nhttps://meli.la/xxxx";
const CANAL = "@novidadesepro";
const DONO = "5562617836";
const LINK_TESTE = "https://meli.la/2U5JWiH";

const token = (env) => (env.TELEGRAM_TOKEN || "").trim().replace(/^bot/, "");

async function tg(env, metodo, dados = {}) {
  const r = await fetch(`https://api.telegram.org/bot${token(env)}/${metodo}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(dados),
  });
  const j = await r.json().catch(() => ({ ok: false }));
  if (!j.ok) console.log("Erro Telegram", metodo, r.status, j.description);
  return j;
}

// Senha entre o Telegram e este bot, calculada a partir do token.
async function senha(env) {
  const h = await crypto.subtle.digest("SHA-256", new TextEncoder().encode("webhook:" + token(env)));
  return [...new Uint8Array(h)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

const esc = (t) => t.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

function desesc(t) {
  const nomes = { amp: "&", quot: '"', lt: "<", gt: ">", apos: "'", nbsp: " " };
  return t.replace(/&(#x[0-9a-f]+|#\d+|\w+);/gi, (tudo, e) => {
    if (/^#x/i.test(e)) return String.fromCodePoint(parseInt(e.slice(2), 16));
    if (e[0] === "#") return String.fromCodePoint(parseInt(e.slice(1), 10));
    return nomes[e] ?? tudo;
  });
}

function preco(t) {
  t = t.replace("R$", "").replace(/\s/g, "");
  if (!/^[0-9.,]*[0-9][0-9.,]*$/.test(t)) return null;
  if (t.includes(",")) t = t.replace(/\./g, "").replace(",", ".");
  else if (t.split(".").length === 2 && t.split(".")[1].length !== 2) t = t.replace(".", "");
  const v = Number(t);
  return Number.isFinite(v) ? v : null;
}

function brl(v) {
  const [i, c] = v.toFixed(2).split(".");
  return i.replace(/\B(?=(\d{3})+(?!\d))/g, ".") + "," + c;
}

function montar(texto, tag) {
  let titulo = "", link = "";
  const precos = [];
  for (const linha of texto.split("\n").map((l) => l.trim()).filter(Boolean)) {
    if (/^http/i.test(linha)) link = linha;
    else if (preco(linha) !== null) precos.push(preco(linha));
    else if (!titulo) titulo = linha;
  }
  if (!link || !titulo) return null;
  if (tag && link.includes("mercadolivre.com") && !link.includes("matt_tool"))
    link += (link.includes("?") ? "&" : "?") + tag;
  const p = [`🔥 <b>${esc(titulo)}</b>`, ""];
  if (precos.length >= 2 && precos[0] > precos[1]) {
    const desc = Math.floor((1 - precos[1] / precos[0]) * 100 + 1e-6);
    p.push(`De <s>R$ ${brl(precos[0])}</s>`, `Por <b>R$ ${brl(precos[1])}</b> (-${desc}%)`);
  } else if (precos.length) p.push(`Por <b>R$ ${brl(precos[precos.length - 1])}</b>`);
  p.push("", `👉 <a href="${esc(link)}">Ver oferta</a>`);
  return p.join("\n");
}

// Abre o link do Mercado Livre e devolve o texto da oferta, ou null.
async function buscar(link) {
  let host;
  try { host = new URL(link).hostname.toLowerCase(); } catch { return null; }
  if (host !== "meli.la" && !/(^|\.)mercadolivre\.com(\.br)?$/.test(host)) return null;
  let pagina;
  try {
    const r = await fetch(link, {
      headers: {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
        "Accept-Language": "pt-BR,pt;q=0.9",
      },
      signal: AbortSignal.timeout(15000),
    });
    if (!r.ok) { console.log("Link respondeu", r.status); return null; }
    pagina = await r.text();
  } catch (e) { console.log("Erro ao abrir o link:", String(e)); return null; }
  const og = pagina.match(/<meta property="og:title" content="([^"]*)"/);
  const m = og && desesc(og[1]).trim().match(/^(.+?) - R\$\s*([0-9.,]+)$/);
  const novo = m && preco(m[2]);
  if (!novo) { console.log("Nao achei nome e preco na pagina."); return null; }
  const linhas = [m[1].trim()];
  // o primeiro preco da pagina e o do produto; so usa o antigo se o atual bater
  const p = pagina.match(/(?:"previous_price":\{"value":([0-9.]+)[^{}]*\},)?"current_price":\{"value":([0-9.]+)/);
  if (p && p[1] && Math.abs(Number(p[2]) - novo) < 0.01) linhas.push(brl(Number(p[1])));
  linhas.push(brl(novo), link);
  return linhas.join("\n");
}

async function processar(msg, env) {
  if (!msg || msg.chat?.type !== "private") return;
  const quem = String(msg.chat.id);
  const falar = (text) => tg(env, "sendMessage", { chat_id: quem, text });
  if (quem !== DONO) return falar("Este bot é privado.");
  const texto = msg.caption || msg.text || "";
  if (texto.trim().startsWith("/")) return falar(AJUDA);

  const posts = [], falhas = [];
  if (texto.split("\n").some((l) => preco(l) !== null)) {
    const post = montar(texto, env.ML_AFILIADO_TAG);
    if (post) posts.push(post);
  } else {
    for (const link of new Set(texto.match(/https?:\/\/(?:(?!https?:\/\/)\S)+/g) || [])) {
      const oferta = await buscar(link);
      const post = oferta && montar(oferta, env.ML_AFILIADO_TAG);
      if (post) posts.push(post); else falhas.push(link);
    }
  }
  for (const link of falhas)
    await falar(`❌ Não consegui ler o preço deste link:\n${link}\n\nMande nome, preço antigo, preço novo e link, um por linha.`);
  if (!posts.length && !falhas.length) return falar("Não entendi. " + AJUDA);
  for (const post of posts) {
    const r = msg.photo
      ? await tg(env, "sendPhoto", { chat_id: CANAL, photo: msg.photo.at(-1).file_id, caption: post, parse_mode: "HTML" })
      : await tg(env, "sendMessage", { chat_id: CANAL, text: post, parse_mode: "HTML" });
    await falar(r.ok ? "✅ Postado no canal!" : "❌ Não consegui postar. Confira se o bot é administrador do canal.");
  }
}

const pagina = (t) => new Response(t, { headers: { "Content-Type": "text/plain; charset=utf-8" } });

export default {
  async fetch(req, env, ctx) {
    const url = new URL(req.url);
    if (req.method === "GET" && url.pathname === "/") {
      const eu = token(env) ? await tg(env, "getMe") : null;
      const oferta = await buscar(LINK_TESTE);
      return pagina(
        `Token: ${!eu ? "FALTA cadastrar TELEGRAM_TOKEN" : eu.ok ? "OK (@" + eu.result.username + ")" : "ERRADO"}\n` +
        `Mercado Livre: ${oferta ? "OK\n\n" + oferta : "BLOQUEADO"}\n`);
    }
    if (req.method === "GET" && url.pathname === "/ligar") {
      if (!token(env)) return pagina("FALTA cadastrar TELEGRAM_TOKEN");
      const r = await tg(env, "setWebhook", { url: url.origin + "/telegram", secret_token: await senha(env), allowed_updates: ["message"] });
      return pagina(r.ok ? "LIGADO! Mande um link para o bot no Telegram." : "Não consegui ligar: " + (r.description || "erro"));
    }
    if (req.method === "POST" && url.pathname === "/telegram") {
      if (!token(env) || req.headers.get("X-Telegram-Bot-Api-Secret-Token") !== (await senha(env))) return new Response("nao", { status: 403 });
      const up = await req.json();
      // responde na hora, para o Telegram nao reenviar a mesma mensagem
      ctx.waitUntil(processar(up.message, env).catch((e) => console.log("Erro:", String(e))));
      return new Response("ok");
    }
    return new Response("nada aqui", { status: 404 });
  },
};
