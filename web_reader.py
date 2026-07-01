#!/usr/bin/env python3
# web_reader v1.1 — a LIVE retrieval tool so the model grounds on the current web, not weights.
#   search <query>   -> top-N results (title, url, snippet)
#   fetch  <url>     -> readable main text of a page
#   read   <query>   -> search + fetch top hits into one evidence pack
# Resilient search: DuckDuckGo HTML endpoint with retry/backoff + UA rotation, and a fallback to the
# lighter lite.duckduckgo.com endpoint (a different rate-limit bucket) when the first is blocked (HTTP 202
# "anomaly"). No headless browser (that's the planned v2 deep-scout for JS/blocked sites). requests + stdlib.
import sys, re, time, html, random, urllib.parse, requests

UAS = [
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:126.0) Gecko/20100101 Firefox/126.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
]
def _hdrs():
    return {"User-Agent": random.choice(UAS),
            "Accept-Language": "en-US,en;q=0.9,ru;q=0.8,ro;q=0.7",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"}
SESSION = requests.Session()

class Blocked(Exception): pass

def _blocked(status, text):
    t = text.lower()
    return status == 202 or "anomaly" in t or "unfortunately, bots use duckduckgo too" in t or \
           ("if this error persists" in t and "result__a" not in text and "result-link" not in text)

def _uddg(href):
    m = re.search(r"uddg=([^&]+)", href)
    u = urllib.parse.unquote(m.group(1)) if m else href
    return u if u.startswith("http") else ("https:" + u if u.startswith("//") else "https://" + u)

def _parse_html(h, n):
    out, blocks = [], re.split(r'class="result__a"', h)[1:]
    snips = re.findall(r'class="result__snippet"[^>]*>(.*?)</a>', h, re.S)
    for i, b in enumerate(blocks[:n]):
        m = re.search(r'href="([^"]+)"[^>]*>(.*?)</a>', b, re.S)
        if not m: continue
        title = re.sub(r"<[^>]+>", "", m.group(2))
        snip = re.sub(r"<[^>]+>", "", snips[i]) if i < len(snips) else ""
        out.append({"title": html.unescape(title.strip()), "url": _uddg(m.group(1)),
                    "snippet": html.unescape(snip.strip())})
    return out

def _parse_lite(h, n):
    out = []
    for href, title in re.findall(r'<a rel="nofollow"[^>]*href="([^"]+)"[^>]*class="result-link"[^>]*>(.*?)</a>', h, re.S)[:n]:
        out.append({"title": html.unescape(re.sub(r"<[^>]+>", "", title).strip()),
                    "url": _uddg(href), "snippet": ""})
    snips = re.findall(r'class="result-snippet"[^>]*>(.*?)</td>', h, re.S)
    for i, s in enumerate(snips[:len(out)]):
        out[i]["snippet"] = html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s)).strip())
    return out

def ddg_search(query, n=5, tries=3):
    backends = [
        ("https://html.duckduckgo.com/html/", _parse_html),
        ("https://lite.duckduckgo.com/lite/", _parse_lite),
    ]
    last = None
    for url, parse in backends:
        for attempt in range(tries):
            try:
                r = SESSION.post(url, data={"q": query}, headers=_hdrs(), timeout=20)
                if _blocked(r.status_code, r.text):
                    last = f"blocked (HTTP {r.status_code}) at {url}"
                    time.sleep(2 * (attempt + 1) + random.random()); continue
                res = parse(r.text, n)
                if res: return res
                last = f"no results parsed at {url} (HTTP {r.status_code})"
                time.sleep(1.5 * (attempt + 1))
            except Exception as e:
                last = f"{type(e).__name__} at {url}: {e}"; time.sleep(1.5)
    raise Blocked(last or "search failed on all backends")

def strip_html(h):
    h = re.sub(r"(?is)<(script|style|noscript|svg|header|footer|nav)[^>]*>.*?</\1>", " ", h)
    h = re.sub(r"(?s)<[^>]+>", " ", h)
    return re.sub(r"\s+", " ", html.unescape(h)).strip()

def fetch(url, limit=2500):
    try:
        r = SESSION.get(url, headers=_hdrs(), timeout=20)
        return r.status_code, strip_html(r.text)[:limit]
    except Exception as e:
        return None, f"[fetch failed: {e}]"

def main():
    if len(sys.argv) < 3:
        print("usage: web_reader.py <search|fetch|read> <query|url> [n]", file=sys.stderr); sys.exit(2)
    cmd, arg = sys.argv[1], sys.argv[2]
    n = int(sys.argv[3]) if len(sys.argv) > 3 else 5
    try:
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
                code, txt = fetch(r["url"], 1200); print(f"page[HTTP {code}]: {txt}\n")
        else:
            print("unknown command", file=sys.stderr); sys.exit(2)
    except Blocked as e:
        print(f"[BLOCKED] {e}\nDuckDuckGo is rate-limiting this IP. Wait a bit, or add the v2 headless deep-scout.",
              file=sys.stderr); sys.exit(4)

if __name__ == "__main__":
    main()
