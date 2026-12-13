import asyncio, os, json
os.environ["LD_LIBRARY_PATH"] = "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu"
from playwright.async_api import async_playwright

CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
OUT = "/workspace/work/cs-aidodo/.qa"
URL = "https://cloud.aidodo.kr/"

OVER = """() => {
  const bad=[]; document.querySelectorAll('body *').forEach(el=>{const r=el.getBoundingClientRect();
    if(r.width>0 && (r.right>window.innerWidth+1.5||r.left<-1.5)){ if(getComputedStyle(el).position!=='fixed') bad.push((el.tagName+'.'+(el.className||'')).slice(0,70)); }});
  return {scrollW:document.documentElement.scrollWidth, innerW:window.innerWidth, bad:bad.slice(0,6)};
}"""

async def main():
    rep = {"console": [], "errors": [], "failed": [], "api": {}}
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        ctx = await b.new_context(viewport={"width": 1440, "height": 900}, locale="ko-KR")
        pg = await ctx.new_page()
        pg.on("console", lambda m: rep["console"].append({"t": m.type, "x": m.text[:220]}) if m.type == "error" else None)
        pg.on("pageerror", lambda e: rep["errors"].append(str(e)[:220]))
        pg.on("requestfailed", lambda r: rep["failed"].append(r.url[:140]))
        pg.on("response", lambda r: rep["api"].__setitem__(r.url.split("?")[0], r.status) if "/v1/cs/" in r.url else None)
        await pg.goto(URL, wait_until="networkidle", timeout=60000)
        await pg.wait_for_timeout(1200)
        rep["hasWidget"] = await pg.evaluate("() => !!document.querySelector('[data-aidodo-cs]')")
        rep["fabRect"] = await pg.evaluate("() => {const h=document.querySelector('[data-aidodo-cs]');if(!h)return null;const f=h.shadowRoot.querySelector('.fab').getBoundingClientRect();return {x:Math.round(f.x),y:Math.round(f.y),w:Math.round(f.width),h:Math.round(f.height),vh:innerHeight,vw:innerWidth}}")
        rep["overflow"] = await pg.evaluate(OVER)
        await pg.screenshot(path=f"{OUT}/c01-cloud-fab.png")
        await pg.evaluate("() => document.querySelector('[data-aidodo-cs]').shadowRoot.querySelector('.fab').click()")
        await pg.wait_for_timeout(600)
        await pg.screenshot(path=f"{OUT}/c02-cloud-open.png")
        await pg.evaluate("""() => { const sr=document.querySelector('[data-aidodo-cs]').shadowRoot; const i=sr.querySelector('.inp'); i.value='우리 회사 업무를 AI 직원에게 맡길 수 있나요?'; sr.querySelector('.form').dispatchEvent(new Event('submit',{cancelable:true,bubbles:true})); }""")
        await pg.wait_for_timeout(9000)
        rep["log"] = await pg.evaluate("() => document.querySelector('[data-aidodo-cs]').shadowRoot.querySelector('.log').innerText.slice(0,700)")
        rep["apiAfterChat"] = dict(rep["api"])
        await pg.screenshot(path=f"{OUT}/c03-cloud-chat.png")
        # intake
        await pg.evaluate("() => document.querySelector('[data-aidodo-cs]').shadowRoot.querySelector('[data-act=intake]').click()")
        await pg.wait_for_timeout(300)
        await pg.evaluate("""() => { const sr=document.querySelector('[data-aidodo-cs]').shadowRoot;
          sr.querySelector('.i-name').value='QA 클라우드 위젯'; sr.querySelector('.i-contact').value='qa-cloud@example.com'; sr.querySelector('.i-body').value='[검증] cloud.aidodo.kr 위젯 접수 테스트입니다.';
          sr.querySelector('[data-act=submit]').click(); }""")
        await pg.wait_for_timeout(5000)
        rep["logAfterIntake"] = await pg.evaluate("() => document.querySelector('[data-aidodo-cs]').shadowRoot.querySelector('.log').innerText.slice(-300)")
        rep["apiAfterIntake"] = dict(rep["api"])
        await pg.screenshot(path=f"{OUT}/c04-cloud-intake.png")
        rep["overflowOpen"] = await pg.evaluate(OVER)
        await ctx.close()

        ctx2 = await b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, device_scale_factor=2, locale="ko-KR")
        pg2 = await ctx2.new_page()
        pg2.on("pageerror", lambda e: rep["errors"].append("m:" + str(e)[:200]))
        pg2.on("console", lambda m: rep["console"].append({"t": "mobile-" + m.type, "x": m.text[:200]}) if m.type == "error" else None)
        await pg2.goto(URL, wait_until="networkidle", timeout=60000)
        await pg2.wait_for_timeout(1200)
        rep["m_overflow_closed"] = await pg2.evaluate(OVER)
        rep["m_fab"] = await pg2.evaluate("() => {const h=document.querySelector('[data-aidodo-cs]'); if(!h) return null; const f=h.shadowRoot.querySelector('.fab').getBoundingClientRect(); return {x:Math.round(f.x),y:Math.round(f.y),w:Math.round(f.width),h:Math.round(f.height),vh:innerHeight}}")
        await pg2.screenshot(path=f"{OUT}/c05-cloud-mobile-fab.png")
        await pg2.evaluate("() => document.querySelector('[data-aidodo-cs]').shadowRoot.querySelector('.fab').click()")
        await pg2.wait_for_timeout(600)
        rep["m_panel"] = await pg2.evaluate("() => {const r=document.querySelector('[data-aidodo-cs]').shadowRoot.querySelector('.panel').getBoundingClientRect(); return {x:Math.round(r.x),right:Math.round(innerWidth-r.right),w:Math.round(r.width),h:Math.round(r.height),bottom:Math.round(innerHeight-r.bottom)}}")
        rep["m_overflow_open"] = await pg2.evaluate(OVER)
        await pg2.screenshot(path=f"{OUT}/c06-cloud-mobile-open.png")
        await ctx2.close()
        await b.close()
    print(json.dumps(rep, ensure_ascii=False, indent=1)[:5000])

asyncio.run(main())
