import json
import os
import time
import urllib.parse
import urllib.request

PALAVRAS = [
    "iphone", "samsung galaxy", "air fryer", "notebook", "smart tv",
    "fone bluetooth jbl", "tenis nike", "tenis adidas", "playstation 5", "xiaomi",
]
DESCONTO_MINIMO = 25
MAX_POR_EXECUCAO = 8
SO_LOJAS_OFICIAIS = True

TG_TOKEN = os.environ["TELEGRAM_TOKEN"]
TG_CHAT = os.environ["TELEGRAM_CHAT_ID"]
ML_ID = os.environ.get("ML_CLIENT_ID", "")
ML_SECRET = os.environ.get("ML_CLIENT_SECRET", "")
AFILIADO = os.environ.get("ML_AFILIADO_TAG", "").replace("&", "&amp;")
ARQ = "enviados.json"


def http(url, data=None, headers=None):
    req = urllib.request.Request(url, data=data, headers=headers or {})
    req.add_header("User-Agent", "Mozilla/5.0 (bot-promocoes)")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode())


def token_ml():
    if not (ML_ID and ML_SECRET):
        return None
    body = urllib.parse.urlencode({
        "grant_type": "client_credentials",
        "client_id": ML_ID,
        "client_secret": ML_SECRET,
    }).encode()
    try:
        return http("https://api.mercadolibre.com/oauth/token", body,
                    {"Content-Type": "application/x-www-form-urlencoded"})["access_token"]
    except Exception as e:
        print("Falha ao gerar token ML:", e)
        return None


def buscar(termo, token):
    params = {"q": termo, "limit": 50, "sort": "relevance"}
    if SO_LOJAS_OFICIAIS:
        params["official_store"] = "all"
    url = "https://api.mercadolibre.com/sites/MLB/search?" + urllib.parse.urlencode(params)
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    try:
        return http(url, headers=headers).get("results", [])
    except Exception as e:
        print(f"Erro buscando '{termo}':", e)
        return []


def enviar(item, desc):
    preco = item["price"]
    orig = item["original_price"]
    link = item["permalink"]
    if AFILIADO:
        link += ("&" if "?" in link else "?") + AFILIADO
    frete = "🚚 Frete grátis\n" if item.get("shipping", {}).get("free_shipping") else ""
    brl = lambda v: f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    titulo = item["title"][:120].replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    texto = (
        f"🔥 <b>{titulo}</b>\n\n"
        f"De <s>R$ {brl(orig)}</s>\n"
        f"Por <b>R$ {brl(preco)}</b>  (-{desc}%)\n"
        f"{frete}\n"
        f"👉 <a href=\"{link}\">Ver oferta</a>"
    )
    body = urllib.parse.urlencode({
        "chat_id": TG_CHAT,
        "photo": item.get("thumbnail", "").replace("-I.jpg", "-O.jpg"),
        "caption": texto,
        "parse_mode": "HTML",
    }).encode()
    try:
        http(f"https://api.telegram.org/bot{TG_TOKEN}/sendPhoto", body)
    except Exception as e:
        print("Falha no Telegram:", e)


def main():
    try:
        enviados = set(json.load(open(ARQ)))
    except Exception:
        enviados = set()

    token = token_ml()
    achados = []
    for termo in PALAVRAS:
        for it in buscar(termo, token):
            orig, preco = it.get("original_price"), it.get("price")
            if not orig or not preco or orig <= preco or it["id"] in enviados:
                continue
            desc = round((1 - preco / orig) * 100)
            if desc >= DESCONTO_MINIMO:
                achados.append((desc, it))
        time.sleep(1)

    achados.sort(key=lambda x: -x[0])
    vistos = set()
    n = 0
    for desc, it in achados:
        if it["id"] in vistos:
            continue
        vistos.add(it["id"])
        enviar(it, desc)
        enviados.add(it["id"])
        n += 1
        time.sleep(3)
        if n >= MAX_POR_EXECUCAO:
            break

    json.dump(sorted(enviados)[-3000:], open(ARQ, "w"))
    print(f"{n} ofertas enviadas.")


if __name__ == "__main__":
    main()
