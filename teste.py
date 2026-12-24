import os, json, urllib.request, urllib.parse, urllib.error


def req(url, data=None, h=None):
    r = urllib.request.Request(url, data=data, headers=h or {})
    r.add_header("User-Agent", "Mozilla/5.0")
    try:
        with urllib.request.urlopen(r, timeout=30) as x:
            return x.status, x.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


body = urllib.parse.urlencode({
    "grant_type": "client_credentials",
    "client_id": os.environ["ML_CLIENT_ID"],
    "client_secret": os.environ["ML_CLIENT_SECRET"],
}).encode()
s, t = req("https://api.mercadolibre.com/oauth/token", body, {"Content-Type": "application/x-www-form-urlencoded"})
print("TOKEN", s)
tok = json.loads(t).get("access_token", "") if s == 200 else ""
H = {"Authorization": "Bearer " + tok} if tok else {}


def show(nome, url):
    s, t = req(url, h=H)
    print("=====", nome, s)
    print(t[:700])
    return s, t


show("busca", "https://api.mercadolibre.com/sites/MLB/search?q=air%20fryer&limit=3")
s, t = show("catalogo", "https://api.mercadolibre.com/products/search?status=active&site_id=MLB&q=air%20fryer&limit=3")
pid = ""
if s == 200:
    r = json.loads(t).get("results", [])
    if r:
        pid = r[0]["id"]
if pid:
    show("produto", "https://api.mercadolibre.com/products/" + pid)
    show("itens_produto", "https://api.mercadolibre.com/products/" + pid + "/items?limit=3")
s, t = show("mais_vendidos", "https://api.mercadolibre.com/highlights/MLB/category/MLB1000")
iid = ""
if s == 200:
    c = json.loads(t).get("content", [])
    print("CONTENT", c[:5])
    for x in c:
        if x.get("type") == "ITEM":
            iid = x["id"]
            break
if iid:
    show("item", "https://api.mercadolibre.com/items/" + iid)
