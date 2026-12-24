import re, urllib.request, urllib.error, http.cookiejar
UAS={"chrome":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36","simples":"bot-promocoes/1.0"}
for link in ["https://meli.la/2U5JWiH","https://meli.la/1A5P84m"]:
    for n,ua in UAS.items():
        op=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        op.addheaders=[("User-Agent",ua),("Accept-Language","pt-BR,pt;q=0.9"),("Accept","text/html")]
        try:
            r=op.open(link,timeout=30); st,u,h=r.status,r.url,r.read().decode("utf8","replace")
        except urllib.error.HTTPError as e: st,u,h=e.code,e.url,e.read().decode("utf8","replace")
        except Exception as e: print("##",n,link,repr(e)); continue
        print("##",n,link,st,u[:200],len(h))
        for m in re.findall(r'<meta[^>]+(?:og:|twitter:)[^>]+>',h)[:12]: print("  M",m[:300])
        print("  T",re.findall(r"<title.*?</title>",h,re.S)[:1])
        for k in ['"current_price"','"previous_price"','andes-money-amount__fraction','"price"']:
            ps=[m.start() for m in re.finditer(re.escape(k),h)]
            print("  K",k,len(ps),[h[p:p+140].replace("\n"," ") for p in ps[:3]])
