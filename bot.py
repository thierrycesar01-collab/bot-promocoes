import html
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request

TOKEN = os.environ["TELEGRAM_TOKEN"]
TOKEN = TOKEN.strip().removeprefix("bot")
CANAL = os.environ["TELEGRAM_CHAT_ID"]
AFILIADO = os.environ.get("ML_AFILIADO_TAG", "")
API = "https://api.telegram.org/bot" + TOKEN + "/"
ARQ_OFFSET = "offset.txt"
ARQ_DONO = "dono.txt"

AJUDA = (
    "Me mande só o link da oferta que eu busco o nome e o preço:\n\n"
    "https://meli.la/xxxx\n\n"
    "Pode mandar vários links na mesma mensagem, um por linha.\n\n"
    "Se quiser escrever você mesmo, mande assim (pode anexar a foto):\n\n"
    "Nome do produto\n"
    "299,90\n"
    "189,90\n"
    "https://meli.la/xxxx"
)


def tg(metodo, **dados):
    body = urllib.parse.urlencode(dados).encode()
    req = urllib.request.Request(API + metodo, data=body)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        print("Erro Telegram", metodo, e.code, e.read().decode()[:300])
        return {"ok": False}


def ler(arq):
    try:
        with open(arq) as f:
            return f.read().strip()
    except Exception:
        return ""


def esc(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def preco(t):
    t = t.replace("R$", "").replace(" ", "").strip()
    if not re.fullmatch(r"[0-9.,]+", t):
        return None
    if "," in t:
        t = t.replace(".", "").replace(",", ".")
    elif t.count(".") == 1 and len(t.split(".")[1]) != 2:
        t = t.replace(".", "")
    try:
        return float(t)
    except ValueError:
        return None


def brl(v):
    return f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def montar(texto):
    titulo, link, precos = "", "", []
    for linha in texto.splitlines():
        linha = linha.strip()
        if not linha:
            continue
        if linha.lower().startswith("http"):
            link = linha
        elif preco(linha) is not None:
            precos.append(preco(linha))
        elif not titulo:
            titulo = linha
    if not link or not titulo:
        return None
    if AFILIADO and "mercadolivre.com" in link and "matt_tool" not in link:
        link += ("&" if "?" in link else "?") + AFILIADO
    partes = [f"🔥 <b>{esc(titulo)}</b>", ""]
    if len(precos) >= 2 and precos[0] > precos[1]:
        desc = int((1 - precos[1] / precos[0]) * 100 + 1e-6)
        partes.append(f"De <s>R$ {brl(precos[0])}</s>")
        partes.append(f"Por <b>R$ {brl(precos[1])}</b> (-{desc}%)")
    elif precos:
        partes.append(f"Por <b>R$ {brl(precos[-1])}</b>")
    partes.append("")
    partes.append(f"👉 <a href=\"{esc(link)}\">Ver oferta</a>")
    return "\n".join(partes)


def buscar(link):
    """Abre o link do Mercado Livre e devolve o texto da oferta, ou None."""
    host = (urllib.parse.urlparse(link).hostname or "").lower()
    if host != "meli.la" and not ("." + host).endswith((".mercadolivre.com.br", ".mercadolivre.com")):
        return None
    req = urllib.request.Request(link, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36",
        "Accept-Language": "pt-BR,pt;q=0.9",
    })
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            pagina = r.read().decode("utf-8", "replace")
    except Exception as e:
        print("Erro ao abrir o link:", e)
        return None
    m = re.search(r'<meta property="og:title" content="([^"]*)"', pagina)
    m = m and re.fullmatch(r"(.+?) - R\$\s*([0-9.,]+)", html.unescape(m.group(1)).strip())
    novo = preco(m.group(2)) if m else None
    if not novo:
        print("Nao achei nome e preco na pagina.")
        return None
    linhas = [m.group(1).strip()]
    # o primeiro preco da pagina e o do produto; so usa o antigo se o atual bater
    p = re.search(r'(?:"previous_price":\{"value":([0-9.]+)[^{}]*\},)?"current_price":\{"value":([0-9.]+)', pagina)
    if p and p.group(1) and abs(float(p.group(2)) - novo) < 0.01:
        linhas.append(brl(float(p.group(1))))
    linhas += [brl(novo), link]
    return "\n".join(linhas)


def montar_posts(texto):
    """Devolve (posts, links que falharam)."""
    if any(preco(li) is not None for li in texto.splitlines() if li.strip()):
        post = montar(texto)
        return ([post] if post else []), []
    links = list(dict.fromkeys(re.findall(r"https?://(?:(?!https?://)\S)+", texto)))
    posts, falhas = [], []
    for link in links:
        oferta = buscar(link)
        post = montar(oferta) if oferta else None
        if post:
            posts.append(post)
        else:
            falhas.append(link)
    return posts, falhas


def main():
    offset = ler(ARQ_OFFSET)
    dono = ler(ARQ_DONO)
    dados = {"timeout": 0}
    if offset:
        dados["offset"] = offset
    eu = tg("getMe")
    print("Bot:", eu.get("result", {}).get("username"))
    dados["allowed_updates"] = '["message"]'
    resp = tg("getUpdates", **dados)
    print("Mensagens na fila:", len(resp.get("result", [])))
    if not resp.get("ok"):
        print("Nao consegui ler as mensagens do bot.")
        return
    n = 0
    for up in resp["result"]:
        offset = str(up["update_id"] + 1)
        msg = up.get("message")
        if not msg or msg.get("chat", {}).get("type") != "private":
            continue
        quem = str(msg["chat"]["id"])
        if not dono:
            dono = quem
            print("Dono definido.")
        if quem != dono:
            tg("sendMessage", chat_id=quem, text="Este bot é privado.")
            continue
        texto = msg.get("caption") or msg.get("text") or ""
        if texto.strip().startswith("/"):
            tg("sendMessage", chat_id=quem, text=AJUDA)
            continue
        posts, falhas = montar_posts(texto)
        for link in falhas:
            tg("sendMessage", chat_id=quem, text="❌ Não consegui ler o preço deste link:\n" + link
               + "\n\nMande nome, preço antigo, preço novo e link, um por linha.")
        if not posts and not falhas:
            tg("sendMessage", chat_id=quem, text="Não entendi. " + AJUDA)
        for post in posts:
            if msg.get("photo"):
                r = tg("sendPhoto", chat_id=CANAL, photo=msg["photo"][-1]["file_id"], caption=post, parse_mode="HTML")
            else:
                r = tg("sendMessage", chat_id=CANAL, text=post, parse_mode="HTML")
            if r.get("ok"):
                n += 1
                tg("sendMessage", chat_id=quem, text="✅ Postado no canal!")
            else:
                tg("sendMessage", chat_id=quem, text="❌ Não consegui postar. Confira se o bot é administrador do canal.")
    if resp["result"]:
        # avisa o Telegram que ja foram lidas, para nenhuma execucao repetir
        tg("getUpdates", offset=offset, limit=1, timeout=0)
    if offset:
        with open(ARQ_OFFSET, "w") as f:
            f.write(offset)
    if dono:
        with open(ARQ_DONO, "w") as f:
            f.write(dono)
    print(f"{n} ofertas postadas.")


if __name__ == "__main__":
    main()
