import asyncio, os, json, threading, functools, http.server, socketserver
os.environ["LD_LIBRARY_PATH"] = "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu"
from playwright.async_api import async_playwright

ROOT = "/workspace/work/cs-aidodo"
CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
OUT = "/workspace/work/cs-aidodo/.qa"
os.makedirs(OUT, exist_ok=True)

class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass

srv = socketserver.TCPServer(("127.0.0.1", 8123), functools.partial(Q, directory=ROOT))
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = "http://127.0.0.1:8123/widget-test.html"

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
        pg.on("console", lambda m: rep["console"].append({"t": m.type, "x": m.text[:200]}) if m.type in ("error", "warning") else None)
        pg.on("pageerror", lambda e: rep["errors"].append(str(e)[:200]))
        pg.on("requestfailed", lambda r: rep["failed"].append(r.url[:120]))
        pg.on("response", lambda r: rep["api"].__setitem__(r.url.split("?")[0], r.status) if "/v1/cs/" in r.url else None)
        await pg.goto(URL, wait_until="networkidle", timeout=45000)
        await pg.wait_for_timeout(500)
        had = await pg.evaluate("() => !!window.AIDODOCS")
        rep["hasApi"] = had
        rep["fabVisible"] = await pg.evaluate("() => {const h=document.querySelector('[data-aidodo-cs]'); const f=h.shadowRoot.querySelector('.fab'); return f.getBoundingClientRect().width>0}")
        # fab vs map buttons overlap (kamf high offset)
        rep["fabRect"] = await pg.evaluate("() => {const h=document.querySelector('[data-aidodo-cs]'); const f=h.shadowRoot.querySelector('.fab').getBoundingClientRect(); return {x:Math.round(f.x),y:Math.round(f.y),w:Math.round(f.width),h:Math.round(f.height)}}")
        await pg.screenshot(path=f"{OUT}/w01-desktop-fab.png")
        await pg.click("[data-aidodo-cs] >> internal:control=enter-frame >> .fab") if False else None
        # click fab inside shadow root
        await pg.evaluate("() => document.querySelector('[data-aidodo-cs]').shadowRoot.querySelector('.fab').click()")
        await pg.wait_for_timeout(500)
        rep["panelOpen"] = await pg.evaluate("() => document.querySelector('[data-aidodo-cs]').shadowRoot.querySelector('.panel').classList.contains('open')")
        await pg.screenshot(path=f"{OUT}/w02-desktop-open.png")
        # ask a question
        await pg.evaluate("""() => { const sr=document.querySelector('[data-aidodo-cs]').shadowRoot; const i=sr.querySelector('.inp'); i.value='가게 예약 문의를 AI가 받아줄 수 있나요?'; sr.querySelector('.form').dispatchEvent(new Event('submit',{cancelable:true,bubbles:true})); }""")
        await pg.wait_for_timeout(7000)
        rep["logAfterAsk"] = await pg.evaluate("() => document.querySelector('[data-aidodo-cs]').shadowRoot.querySelector('.log').innerText.slice(0,600)")
        rep["apiAfterAsk"] = dict(rep["api"])
        await pg.screenshot(path=f"{OUT}/w03-desktop-chat.png")
        # intake
        await pg.evaluate("() => document.querySelector('[data-aidodo-cs]').shadowRoot.querySelector('[data-act=intake]').click()")
        await pg.wait_for_timeout(300)
        await pg.evaluate("""() => { const sr=document.querySelector('[data-aidodo-cs]').shadowRoot;
          sr.querySelector('.i-name').value='QA 위젯 검증'; sr.querySelector('.i-contact').value='qa-widget@example.com'; sr.querySelector('.i-body').value='[검증] 위젯에서 접수되는지 확인합니다.';
          sr.querySelector('[data-act=submit]').click(); }""")
        await pg.wait_for_timeout(4000)
        rep["afterIntake"] = await pg.evaluate("() => document.querySelector('[data-aidodo-cs]').shadowRoot.querySelector('.log').innerText.slice(-260)")
        rep["apiAfterIntake"] = dict(rep["api"])
        await pg.screenshot(path=f"{OUT}/w04-desktop-intake.png")
        rep["overflow"] = await pg.evaluate(OVER)
        await ctx.close()

        # mobile
        ctx2 = await b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, device_scale_factor=2, locale="ko-KR")
        pg2 = await ctx2.new_page()
        pg2.on("pageerror", lambda e: rep["errors"].append("m:" + str(e)[:200]))
        pg2.on("console", lambda m: rep["console"].append({"t": "mobile-" + m.type, "x": m.text[:200]}) if m.type == "error" else None)
        await pg2.goto(URL, wait_until="networkidle", timeout=45000)
        await pg2.wait_for_timeout(500)
        rep["m_fab"] = await pg2.evaluate("() => {const f=document.querySelector('[data-aidodo-cs]').shadowRoot.querySelector('.fab').getBoundingClientRect(); return {x:Math.round(f.x),y:Math.round(f.y),w:Math.round(f.width),h:Math.round(f.height),vh:innerHeight}}")
        rep["m_overflow_closed"] = await pg2.evaluate(OVER)
        await pg2.screenshot(path=f"{OUT}/w05-mobile-closed.png")
        await pg2.evaluate("() => document.querySelector('[data-aidodo-cs]').shadowRoot.querySelector('.fab').click()")
        await pg2.wait_for_timeout(500)
        rep["m_panel"] = await pg2.evaluate("() => {const r=document.querySelector('[data-aidodo-cs]').shadowRoot.querySelector('.panel').getBoundingClientRect(); return {x:Math.round(r.x),right:Math.round(innerWidth-r.right),w:Math.round(r.width),h:Math.round(r.height),bottom:Math.round(innerHeight-r.bottom)}}")
        rep["m_overflow_open"] = await pg2.evaluate(OVER)
        await pg2.screenshot(path=f"{OUT}/w06-mobile-open.png")
        await pg2.evaluate("() => document.querySelector('[data-aidodo-cs]').shadowRoot.querySelector('[data-act=intake]').click()")
        await pg2.wait_for_timeout(300)
        await pg2.screenshot(path=f"{OUT}/w07-mobile-intake.png")
        await ctx2.close()
        await b.close()
    print(json.dumps(rep, ensure_ascii=False, indent=1)[:5000])

asyncio.run(main())
