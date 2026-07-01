#!/usr/bin/env python3
# web_reader v1 (viability test) — a LIVE retrieval tool so the model grounds on the current web, not weights.
#   search <query>        -> top-N results (title, url, snippet) via DuckDuckGo HTML (scrape-friendly, no JS)
#   fetch <url>           -> readable main text of a page
#   read <query>          -> search + fetch the top hits, print an evidence pack the model can ground on
# No headless browser (that's v2 deep-scout for JS/blocked sites). Pure requests + stdlib parsing.
import sys, re, html, urllib.parse, requests

UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/124.0 Safari/537.36")
HDRS = {"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9,ru;q=0.8,ro;q=0.7"}

def ddg_search(query, n=5):
    r = requests.post("https://html.duckduckgo.com/html/", data={"q": query},
                      headers=HDRS, timeout=20)
    r.raise_for_status()
    h = r.text
    out = []
    # each result: <a class="result__a" href="...">title</a> ... <a class="result__snippet">snippet</a>
    blocks = re.split(r'class="result__a"', h)[1:]
    snips = re.findall(r'class="result__snippet"[^>]*>(.*?)</a>', h, re.S)
    for i, b in enumerate(blocks[:n]):
        m = re.search(r'href="([^"]+)"[^>]*>(.*?)</a>', b, re.S)
        if not m:
            continue
        href, title = m.group(1), re.sub(r"<[^>]+>", "", m.group(2))
        # DDG wraps target in /l/?uddg=<encoded>
        um = re.search(r"uddg=([^&]+)", href)
        url = urllib.parse.unquote(um.group(1)) if um else href
        snip = re.sub(r"<[^>]+>", "", snips[i]) if i < len(snips) else ""
        out.append({"title": html.unescape(title.strip()),
                    "url": url if url.startswith("http") else "https:" + url,
                    "snippet": html.unescape(snip.strip())})
    return out

def strip_html(h):
    h = re.sub(r"(?is)<(script|style|noscript|svg|header|footer|nav)[^>]*>.*?</\1>", " ", h)
    h = re.sub(r"(?s)<[^>]+>", " ", h)
    h = html.unescape(h)
    return re.sub(r"\s+", " ", h).strip()

def fetch(url, limit=2500):
    try:
        r = requests.get(url, headers=HDRS, timeout=20)
        code = r.status_code
        txt = strip_html(r.text)
        return code, txt[:limit]
    except Exception as e:
        return None, f"[fetch failed: {e}]"

def main():
    if len(sys.argv) < 3:
        print("usage: web_reader.py <search|fetch|read> <query|url> [n]", file=sys.stderr); sys.exit(2)
    cmd, arg = sys.argv[1], sys.argv[2]
    n = int(sys.argv[3]) if len(sys.argv) > 3 else 5
    if cmd == "search":
        for i, r in enumerate(ddg_search(arg, n), 1):
            print(f"{i}. {r['title']}\n   {r['url']}\n   {r['snippet']}\n")
    elif cmd == "fetch":
        code, txt = fetch(arg); print(f"[HTTP {code}]\n{txt}")
    elif cmd == "read":
        res = ddg_search(arg, n)
        print(f"=== EVIDENCE PACK for: {arg} ===\n")
        for i, r in enumerate(res, 1):
            print(f"--- [{i}] {r['title']}\n{r['url']}\nsnippet: {r['snippet']}")
            code, txt = fetch(r["url"], 1200)
            print(f"page[HTTP {code}]: {txt}\n")
    else:
        print("unknown command", file=sys.stderr); sys.exit(2)

if __name__ == "__main__":
    main()
