import os
os.environ.update(TELEGRAM_TOKEN="x", TELEGRAM_CHAT_ID="@c")
import bot
A, B = "https://meli.la/2U5JWiH", "https://meli.la/1A5P84m"
def fake(m, **d):
    if m == "getUpdates":
        if d.get("limit"): return {"ok": True, "result": []}
        ts = ["/start", A, A + "\n" + B, "Olha o que eu encontrei! " + B, A + A, "oi", "https://meli.la/xxxx", "https://example.com/a", "Nome\n299,90\n189,90\n" + A]
        return {"ok": True, "result": [{"update_id": i, "message": {"chat": {"id": 9, "type": "private"}, "text": t}} for i, t in enumerate(ts)]}
    print("->", m, d.get("chat_id"), repr(d.get("text")))
    return {"ok": True, "result": {}}
bot.tg = fake
bot.ler = lambda a: ""
bot.main()
