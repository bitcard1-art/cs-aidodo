import asyncio, os, json
os.environ["LD_LIBRARY_PATH"] = "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu"
from playwright.async_api import async_playwright

CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
BASE = "https://cs.aidodo.kr/"
OUT = "/workspace/work/cs-aidodo/.qa/geo-files"
os.makedirs(OUT, exist_ok=True)

OVERFLOW_JS = """() => {
  const bad = [];
  document.querySelectorAll('body *').forEach(el => {
    const r = el.getBoundingClientRect();
    if (r.width > 0 && (r.right > window.innerWidth + 1.5 || r.left < -1.5)) {
      if (getComputedStyle(el).position !== 'fixed') bad.push((el.tagName + '.' + (el.className || '')).slice(0, 80));
    }
  });
  return { scrollW: document.documentElement.scrollWidth, innerW: window.innerWidth, bad: bad.slice(0, 8) };
}"""

META_JS = """() => ({
  canonical: (document.querySelector('link[rel=canonical]')||{}).href || null,
  hreflangs: [...document.querySelectorAll('link[rel=alternate][hreflang]')].map(l => l.hreflang + '=' + l.href),
  og: [...document.querySelectorAll('meta[property^="og:"]')].map(m => m.getAttribute('property') + '=' + m.getAttribute('content').slice(0, 60)),
  jsonld: [...document.querySelectorAll('script[type="application/ld+json"]')].map(s => { try { const d = JSON.parse(s.textContent); const t = []; const walk = n => { if (Array.isArray(n)) n.forEach(walk); else if (n && typeof n === 'object') { if (n['@type']) t.push(n['@type']); ['@graph','mainEntity'].forEach(k => n[k] && walk(n[k])); } }; walk(d); return t; } catch (e) { return 'PARSE_ERROR'; } }),
  faqVisible: (() => { const s = document.querySelector('#faq'); if (!s) return null; const r = s.getBoundingClientRect(); return { h2: (s.querySelector('h2')||{}).textContent || null, questions: s.querySelectorAll('h3').length, answers: s.querySelectorAll('p').length, height: Math.round(r.height), panelPad: getComputedStyle(s.querySelector('.panel')).padding }; })(),
  h1: document.querySelectorAll('h1').length
})"""

async def shot(page, name, selector=None, full=False):
    path = os.path.join(OUT, name)
    if selector:
        el = await page.query_selector(selector)
        if el:
            await el.scroll_into_view_if_needed()
            await page.wait_for_timeout(200)
            await el.screenshot(path=path)
            return path
    await page.screenshot(path=path, full_page=full)
    return path

async def main():
    rep = {"desktop": {}, "mobile": {}, "console": [], "pageerrors": [], "net": [], "files": {}}
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        for label, vp in (("desktop", {"width": 1440, "height": 900}), ("mobile", {"width": 390, "height": 844})):
            ctx = await b.new_context(viewport=vp, locale="ko-KR")
            page = await ctx.new_page()
            page.on("console", lambda m: rep["console"].append({"type": m.type, "text": m.text[:300], "w": label}) if m.type == "error" else None)
            page.on("pageerror", lambda e: rep["pageerrors"].append({"err": str(e)[:300], "w": label}))
            page.on("requestfailed", lambda r: rep["net"].append({"url": r.url[:160], "w": label}))
            await page.goto(BASE, wait_until="networkidle", timeout=60000)
            await page.wait_for_timeout(600)
            rep[label]["title"] = await page.title()
            rep[label]["meta"] = await page.evaluate(META_JS)
            rep[label]["overflow"] = await page.evaluate(OVERFLOW_JS)
            rep[label]["faqText"] = (await page.inner_text("#faq"))[:500] if await page.query_selector("#faq") else None
            await shot(page, f"{label}-home.png")
            await shot(page, f"{label}-faq.png", selector="#faq")
            # 언어 5종 hreflang 대상이 실제로 열리는지
            if label == "desktop":
                st = {}
                for lang in ("en", "ja", "vi", "zh"):
                    await page.goto(BASE + "?lang=" + lang, wait_until="networkidle", timeout=60000)
                    await page.wait_for_timeout(400)
                    st[lang] = {"lang": await page.input_value("#langSelect"), "agent": (await page.inner_text("#agentName"))[:60]}
                    await shot(page, f"{label}-lang-{lang}.png")
                rep[label]["langs"] = st
            await ctx.close()
        await b.close()
    import urllib.request
    for path in ("llms.txt", "llms-full.txt", "sitemap.xml", "robots.txt"):
        try:
            with urllib.request.urlopen(BASE + path, timeout=30) as r:
                body = r.read()
                rep["files"][path] = {"status": r.status, "ctype": r.headers.get("content-type"), "bytes": len(body)}
        except Exception as e:
            rep["files"][path] = {"error": str(e)[:200]}
    json.dump(rep, open(os.path.join(OUT, "report.json"), "w"), ensure_ascii=False, indent=1)
    print(json.dumps({k: rep[k] for k in ("files", "console", "pageerrors", "net")}, ensure_ascii=False)[:1200])
    for label in ("desktop", "mobile"):
        m = rep[label]["meta"]
        print(label, "h1", m["h1"], "canonical", m["canonical"], "hreflang", len(m["hreflangs"]), "og", len(m["og"]), "jsonld", m["jsonld"], "faq", m["faqVisible"])
        print(label, "overflow", rep[label]["overflow"])
    print("langs", rep["desktop"].get("langs"))

asyncio.run(main())
