import asyncio, os, json
os.environ["LD_LIBRARY_PATH"] = "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu"
from playwright.async_api import async_playwright

CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
OUT = "/workspace/work/cs-aidodo/.qa"
KEY = os.environ.get("PLATFORM_ADMIN_KEY", "")

OVER = """() => {
  const bad=[]; document.querySelectorAll('body *').forEach(el=>{const r=el.getBoundingClientRect();
    if(r.width>0 && (r.right>window.innerWidth+1.5||r.left<-1.5)){ if(getComputedStyle(el).position!=='fixed') bad.push((el.tagName+'.'+(el.className||'')).slice(0,60)); }});
  return {scrollW:document.documentElement.scrollWidth, innerW:window.innerWidth, bad:bad.slice(0,5)};
}"""

async def main():
    rep = {"console": [], "errors": [], "net": [], "api": {}}
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        # ── cs.aidodo.kr 데스크톱
        ctx = await b.new_context(viewport={"width": 1440, "height": 900}, locale="ko-KR")
        pg = await ctx.new_page()
        pg.on("console", lambda m: rep["console"].append(m.text[:200]) if m.type == "error" else None)
        pg.on("pageerror", lambda e: rep["errors"].append(str(e)[:200]))
        pg.on("requestfailed", lambda r: rep["net"].append(r.url[:120]))
        pg.on("response", lambda r: rep["api"].__setitem__(r.url.split("?")[0], r.status) if "/v1/cs/" in r.url else None)
        await pg.goto("https://cs.aidodo.kr/?site=cloud", wait_until="networkidle", timeout=60000)
        await pg.wait_for_timeout(800)
        rep["d_title"] = await pg.title()
        rep["d_agent"] = await pg.inner_text("#agentName")
        rep["d_langs"] = await pg.eval_on_selector_all("#langSelect option", "els => els.map(e => e.value)")
        rep["d_overflow"] = await pg.evaluate(OVER)
        await pg.fill("#chatInput", "AI 직원 도입 비용이 궁금해요")
        await pg.click("#composer .send")
        await pg.wait_for_timeout(9000)
        rep["d_reply"] = (await pg.inner_text(".msg.bot:last-of-type"))[:420]
        rep["d_api"] = dict(rep["api"])
        await pg.screenshot(path=f"{OUT}/40-final-desktop-ko.png", full_page=True)
        await pg.select_option("#langSelect", "en")
        await pg.wait_for_timeout(900)
        rep["d_en_tab"] = await pg.inner_text("nav.tabs button[data-view='consult']")
        await pg.screenshot(path=f"{OUT}/41-final-desktop-en.png", full_page=True)
        rep["d_overflow_en"] = await pg.evaluate(OVER)
        await ctx.close()

        # ── cs.aidodo.kr 모바일
        ctx2 = await b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, device_scale_factor=2, locale="ko-KR")
        pg2 = await ctx2.new_page()
        pg2.on("pageerror", lambda e: rep["errors"].append("m:" + str(e)[:200]))
        pg2.on("console", lambda m: rep["console"].append("m:" + m.text[:200]) if m.type == "error" else None)
        await pg2.goto("https://cs.aidodo.kr/?site=kamf", wait_until="networkidle", timeout=60000)
        await pg2.wait_for_timeout(800)
        rep["m_overflow"] = await pg2.evaluate(OVER)
        await pg2.screenshot(path=f"{OUT}/42-final-mobile-ko.png", full_page=True)
        await ctx2.close()

        # ── 어드민 CS (빈 원장 상태)
        ctx3 = await b.new_context(viewport={"width": 1440, "height": 950}, locale="ko-KR")
        await ctx3.add_init_script("try{sessionStorage.setItem('krx.admin.key', " + json.dumps(KEY) + ");}catch(e){}")
        pg3 = await ctx3.new_page()
        pg3.on("pageerror", lambda e: rep["errors"].append("a:" + str(e)[:200]))
        pg3.on("console", lambda m: rep["console"].append("a:" + m.text[:200]) if m.type == "error" else None)
        api3 = {}
        pg3.on("response", lambda r: api3.__setitem__(r.url.split("?")[0].replace("https://api.aidodo.kr", ""), r.status) if "/v1/admin/cs" in r.url else None)
        await pg3.goto("https://cloud.aidodo.kr/admin/", wait_until="networkidle", timeout=60000)
        await pg3.wait_for_timeout(1500)
        await pg3.click("nav.side .nav-btn[data-view='cs']")
        await pg3.wait_for_timeout(3000)
        rep["a_stats"] = await pg3.eval_on_selector_all("#csBody .stats .stat", "els => els.map(e => e.innerText.replace(/\\n/g,' | '))")
        rep["a_pending"] = await pg3.inner_text("#csBody .panel:first-of-type .panel-body")
        rep["a_api"] = api3
        rep["a_navBadge"] = await pg3.inner_text("#navCs")
        await pg3.screenshot(path=f"{OUT}/43-final-admin-cs.png", full_page=True)
        await ctx3.close()
        await b.close()
    print(json.dumps(rep, ensure_ascii=False, indent=1)[:4500])

asyncio.run(main())
