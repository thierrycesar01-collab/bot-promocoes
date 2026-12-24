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
    "Me mande a oferta assim (pode anexar a foto do produto):\n\n"
    "Nome do produto\n"
    "299,90\n"
    "189,90\n"
    "https://meli.la/xxxx\n\n"
    "Linha 1: nome. Depois o preço antigo e o preço novo. Por último o link."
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
        desc = round((1 - precos[1] / precos[0]) * 100)
        partes.append(f"De <s>R$ {brl(precos[0])}</s>")
        partes.append(f"Por <b>R$ {brl(precos[1])}</b> (-{desc}%)")
    elif precos:
        partes.append(f"Por <b>R$ {brl(precos[-1])}</b>")
    partes.append("")
    partes.append(f"👉 <a href=\"{esc(link)}\">Ver oferta</a>")
    return "\n".join(partes)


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
        post = montar(texto)
        if not post:
            tg("sendMessage", chat_id=quem, text="Não entendi. " + AJUDA)
            continue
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
