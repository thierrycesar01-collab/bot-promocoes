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

s, t = req("https://api.mercadolibre.com/highlights/MLB/category/MLB1000", h=H)
ids = [x["id"] for x in json.loads(t).get("content", []) if x.get("type") == "PRODUCT"][:4]
print("IDS", ids)
item_id = ""
for pid in ids:
    s, t = req("https://api.mercadolibre.com/products/" + pid, h=H)
    p = json.loads(t)
    print("=====", pid, s, p.get("name"))
    print("PERMALINK", p.get("permalink"))
    print("WINNER", json.dumps(p.get("buy_box_winner"))[:900])
    w = p.get("buy_box_winner") or {}
    if w.get("item_id") and not item_id:
        item_id = w["item_id"]
if item_id:
    s, t = req("https://api.mercadolibre.com/items/" + item_id, h=H)
    print("===== item", s, t[:500])
    s, t = req("https://api.mercadolibre.com/items?ids=" + item_id, h=H)
    print("===== items_multi", s, t[:500])
    s, t = req("https://api.mercadolibre.com/items/" + item_id + "/prices", h=H)
    print("===== prices", s, t[:500])
