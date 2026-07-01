# web-reader — for Claude Opus

A tiny **live-retrieval** tool so an LLM grounds its answer on the **current web**, not on its weights or a stale index.

```
search <query>   -> top-N results (title, url, snippet) via DuckDuckGo HTML (scrape-friendly, no JS)
fetch  <url>     -> readable main text of a page
read   <query>   -> search + fetch the top hits into one evidence pack the model reads
```

## Why — this is external grounding, not self-judgment

An LLM asked "is company X legit?" or "what changed this week?" answers from *training data* — which is frozen and often wrong on anything recent or niche. `web-reader` pulls the **actual pages right now** so the model can check its claims against evidence it can cite.

That distinction is the whole point:

- **Self-verification** — asking the model "are you sure?" — is an echo. The same weights that produced the answer judge the answer. It rubber-stamps or hallucinates a critique. (Multi-agent "critic bot" setups usually do exactly this.)
- **External verification** — checking the answer against a *retrieved source* — is grounding. The signal comes from outside the model.

`web-reader` supplies the outside. Use it as the retrieval half of a grounded pipeline: **retrieve → the answer's claims must trace to the fetched text → otherwise say "not found."** Cite sources; abstain when the evidence is thin.

## Real test

Asked to vet a company ("Cobalt Lab", from a job post that pitched itself as an AI role), training data + a general search were inconclusive — the name is generic. `web-reader read "Cobalt Lab"` pulled the owner, the registration, and five recruiting channels all self-describing as **an iGaming / Rust-skins gambling platform** — grounding a question the model could not answer from weights. That's the job.

## Install & use

```bash
pip install requests
python3 web_reader.py search "who founded Anthropic" 5
python3 web_reader.py fetch  "https://example.com/article"
python3 web_reader.py read   "Cobalt Lab company"
```

## Caveats

- **DuckDuckGo** is used because Google actively blocks scrapers (bot-checks, changing markup, ToS). Even DDG rate-limits bursts (HTTP 202 "anomaly"), so v1.1 adds **retry + backoff, User-Agent rotation, and a fallback to the lighter `lite.duckduckgo.com` endpoint** (a separate rate-limit bucket). It recovers from most transient blocks; on a hard block it exits with a clear `[BLOCKED]` message instead of silent empty. Parsing is still best-effort.
- **No JavaScript.** Pages that render content client-side, or block plain requests (401 / bot-walls — think TikTok, some Google properties, gated forms), won't yield text here. That's the planned **v2 "deep-scout"**: a headless browser (playwright) that renders JS and gets past simple blocks.
- **Best-effort, not a source of truth.** It hands the model raw evidence; the grounding decision (does the claim trace to the text?) stays with the model + a gate.

## Roadmap

- v2: headless-browser deep-scout for JS/blocked pages and Google's AI overview.
- structured evidence-pack output (JSON) + a claim→source trace helper.

## License

MIT.
