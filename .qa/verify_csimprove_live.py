"""cs.aidodo.kr 라이브 검증 — 배포된 FAQ 9문항·JSON-LD·접수 힌트·위젯 FAQ 링크."""
import json
import os
import sys

os.environ["LD_LIBRARY_PATH"] = "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu"
from playwright.sync_api import sync_playwright

CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
OUT = "/workspace/work/cs-aidodo/.qa/csimprove"
OVER = """() => {
  const bad=[]; document.querySelectorAll('body *').forEach(el=>{const r=el.getBoundingClientRect();
    if(r.width>0 && (r.right>window.innerWidth+1.5||r.left<-1.5)){ const cs=getComputedStyle(el); if(cs.position!=='fixed'&&cs.position!=='sticky') bad.push((el.tagName+'.'+(el.className||'')).slice(0,60)); }});
  return {scrollW:document.documentElement.scrollWidth, innerW:window.innerWidth, bad:bad.slice(0,6)};
}"""

rep = {"console": [], "errors": [], "runs": {}}
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
    for w, h, tag in ((1440, 900, "live-desktop"), (390, 844, "live-mobile")):
        ctx = b.new_context(viewport={"width": w, "height": h}, locale="ko-KR", is_mobile=(tag.endswith("mobile")),
                            has_touch=tag.endswith("mobile"))
        pg = ctx.new_page()
        pg.on("console", lambda m: rep["console"].append(m.text[:200]) if m.type == "error" else None)
        pg.on("pageerror", lambda e: rep["errors"].append(str(e)[:200]))
        pg.goto("https://cs.aidodo.kr/", wait_until="networkidle", timeout=45000)
        r = {}
        r["h3"] = pg.eval_on_selector_all("#faq h3", "els => els.length")
        r["lead"] = pg.inner_text("#faq .section-head .muted")
        r["ld"] = pg.evaluate("""() => {
          const out=[];
          document.querySelectorAll('script[type="application/ld+json"]').forEach(s=>{ try{ const j=JSON.parse(s.textContent); out.push(j["@type"] || (j["@graph"]||[]).map(x=>x["@type"]).join("+")); }catch(e){ out.push("PARSE_ERROR"); } });
          return out; }""")
        r["faq_ld_count"] = pg.evaluate("""() => { const s=[...document.querySelectorAll('script[type="application/ld+json"]')].find(x=>x.textContent.includes('FAQPage')); return s ? JSON.parse(s.textContent).mainEntity.length : -1; }""")
        r["overflow"] = pg.evaluate(OVER)
        pg.evaluate("() => document.getElementById('intakeModal').classList.add('open')")
        pg.wait_for_timeout(250)
        r["hint"] = pg.inner_text('[data-i18n="catHint"]')[:60]
        pg.screenshot(path=f"{OUT}/{tag}-intake.png")
        rep["runs"][tag] = r
        ctx.close()

    # 라이브 임베드 위젯 (kamf)
    ctx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, locale="ko-KR")
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: rep["errors"].append("widget:" + str(e)[:200]))
    pg.goto("https://kamf.aidodo.kr/", wait_until="domcontentloaded", timeout=45000)
    pg.wait_for_timeout(2500)
    pg.evaluate("() => window.AIDODOCS && window.AIDODOCS.open()")
    pg.wait_for_timeout(600)
    rep["runs"]["live-widget"] = pg.evaluate(
        "() => { const sr=document.querySelector('[data-aidodo-cs]').shadowRoot; return {links: Array.from(sr.querySelectorAll('.foot .link')).map(e=>(e.innerText||'').trim()+'|'+(e.getAttribute('href')||'')), panel: Math.round(sr.querySelector('.panel').getBoundingClientRect().width)}; }"
    )
    pg.screenshot(path=f"{OUT}/live-mobile-widget.png")
    ctx.close()
    b.close()

d = rep["runs"]["live-desktop"]
m = rep["runs"]["live-mobile"]
ok = (
    d["h3"] == 9 and m["h3"] == 9 and d["faq_ld_count"] == 9 and "PARSE_ERROR" not in d["ld"]
    and "아홉" in d["lead"] and d["overflow"]["bad"] == [] and m["overflow"]["bad"] == []
    and not rep["console"] and not rep["errors"]
    and any("cs.aidodo.kr/#faq" in x for x in rep["runs"]["live-widget"]["links"])
)
print(json.dumps({**rep, "verdict": "PASS" if ok else "FAIL"}, ensure_ascii=False, indent=1))
sys.exit(0 if ok else 1)
