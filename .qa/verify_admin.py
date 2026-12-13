import asyncio, os, json
os.environ["LD_LIBRARY_PATH"] = "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu"
from playwright.async_api import async_playwright

CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
OUT = "/workspace/work/cs-aidodo/.qa"
URL = "https://cloud.aidodo.kr/admin/"
KEY = os.environ.get("PLATFORM_ADMIN_KEY", "")

OVER = """() => {
  const bad=[]; document.querySelectorAll('body *').forEach(el=>{const r=el.getBoundingClientRect();
    if(r.width>0 && (r.right>window.innerWidth+1.5||r.left<-1.5)){ if(getComputedStyle(el).position!=='fixed') bad.push((el.tagName+'.'+(el.className||'')).slice(0,70)); }});
  return {scrollW:document.documentElement.scrollWidth, innerW:window.innerWidth, bad:bad.slice(0,6)};
}"""

async def main():
    rep = {"console": [], "errors": [], "api": {}}
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        ctx = await b.new_context(viewport={"width": 1440, "height": 950}, locale="ko-KR")
        await ctx.add_init_script("try{sessionStorage.setItem('krx.admin.key', " + json.dumps(KEY) + ");}catch(e){}")
        pg = await ctx.new_page()
        pg.on("console", lambda m: rep["console"].append({"t": m.type, "x": m.text[:200]}) if m.type == "error" else None)
        pg.on("pageerror", lambda e: rep["errors"].append(str(e)[:200]))
        pg.on("response", lambda r: rep["api"].__setitem__(r.url.split("?")[0].replace("https://api.aidodo.kr", ""), r.status) if "/v1/admin/cs" in r.url or "/v1/kamf/stats" in r.url else None)
        await pg.goto(URL, wait_until="networkidle", timeout=60000)
        await pg.wait_for_timeout(1500)
        rep["loggedIn"] = await pg.evaluate("() => !document.querySelector('#app').classList.contains('hidden')")
        # CS 뷰
        await pg.click("nav.side .nav-btn[data-view='cs']")
        await pg.wait_for_timeout(3500)
        rep["title"] = await pg.inner_text("#csTitle")
        rep["stats"] = await pg.eval_on_selector_all("#csBody .stats .stat", "els => els.map(e => e.innerText.replace(/\\n/g,' | '))")
        rep["pendingCards"] = await pg.eval_on_selector_all("#csBody .cs-card", "els => els.map(e => e.innerText.slice(0,140))")
        rep["siteRows"] = await pg.eval_on_selector_all("#csBody table.tbl tbody tr", "els => els.slice(0,12).map(e => e.innerText.replace(/\\n/g,' | '))")
        rep["navBadge"] = await pg.inner_text("#navCs")
        rep["overflow"] = await pg.evaluate(OVER)
        await pg.screenshot(path=f"{OUT}/30-admin-cs-1440-ko.png", full_page=True)

        # 승인 액션 (첫 대기 카드)
        cards = await pg.query_selector_all("#csBody .cs-card")
        if cards:
            note = await cards[0].query_selector("[data-cs-note]")
            await note.fill("[검증] 대표 승인 — 화면 액션 확인")
            await (await cards[0].query_selector('[data-cs-act="approve"]')).click()
            await pg.wait_for_timeout(3500)
            rep["afterApprove"] = await pg.eval_on_selector_all("#csBody .cs-card", "els => els.map(e => e.innerText.slice(0,120))")
            rep["afterApproveStats"] = await pg.eval_on_selector_all("#csBody .stats .stat", "els => els.map(e => e.innerText.replace(/\\n/g,' | '))")
            await pg.screenshot(path=f"{OUT}/31-admin-cs-approved.png", full_page=True)

        # 언어 EN
        await pg.select_option("#adminLang", "en")
        await pg.wait_for_timeout(1200)
        rep["enTitle"] = await pg.inner_text("#csTitle")
        rep["enLead"] = (await pg.inner_text("#csLead"))[:120]
        await pg.screenshot(path=f"{OUT}/32-admin-cs-1440-en.png", full_page=True)
        # KAMF 사이드
        rep["sideKamf"] = {"consent": await pg.inner_text("#sideKamfConsent"), "ai": await pg.inner_text("#sideKamfAi"),
                            "link": await pg.eval_on_selector(".side-links a[href*='kamf']", "e => e.getAttribute('href')")}
        rep["api"] = dict(rep["api"])
        await ctx.close()

        # 모바일 390
        ctx2 = await b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, device_scale_factor=2, locale="ko-KR")
        await ctx2.add_init_script("try{sessionStorage.setItem('krx.admin.key', " + json.dumps(KEY) + ");}catch(e){}")
        pg2 = await ctx2.new_page()
        pg2.on("pageerror", lambda e: rep["errors"].append("m:" + str(e)[:200]))
        pg2.on("console", lambda m: rep["console"].append({"t": "mobile-" + m.type, "x": m.text[:200]}) if m.type == "error" else None)
        await pg2.goto(URL, wait_until="networkidle", timeout=60000)
        await pg2.wait_for_timeout(1500)
        await pg2.click("nav.side .nav-btn[data-view='cs']")
        await pg2.wait_for_timeout(3500)
        rep["m_overflow"] = await pg2.evaluate(OVER)
        await pg2.screenshot(path=f"{OUT}/33-admin-cs-390-ko.png", full_page=True)
        await ctx2.close()
        await b.close()
    print(json.dumps(rep, ensure_ascii=False, indent=1)[:6000])

asyncio.run(main())
