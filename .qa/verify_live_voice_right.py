# 실시간 음성 상담 버튼 오른쪽 배치 QA — 360/390/412/1440 · 넘침 0 · 콘솔/페이지 오류 0 · 패널 폭 100% 확인.
import os, sys, json, threading, functools, http.server, socketserver
os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright

CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
ROOT = "/workspace/work/cs-aidodo"
PORT = 8912
BASE_ARG = sys.argv[1] if len(sys.argv) > 1 else ""
if BASE_ARG:
    BASE = BASE_ARG
    srv = None
else:
    Handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT)
    class Q(socketserver.TCPServer):
        allow_reuse_address = True
    srv = Q(("127.0.0.1", PORT), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    BASE = f"http://127.0.0.1:{PORT}/"

report = {"base": BASE, "views": {}}
GEOM = """() => {
  const q = s => document.querySelector(s);
  const r = el => { const b = el.getBoundingClientRect(); return {l:Math.round(b.left), r:Math.round(b.right), t:Math.round(b.top), b:Math.round(b.bottom), w:Math.round(b.width), h:Math.round(b.height)}; };
  const btn = q('#liveVoiceBtn'), bar = q('.live-voice-bar'), form = q('#composer'), panel = q('#livePanel'), chat = q('.panel');
  const cs = getComputedStyle(bar);
  return {
    vw: window.innerWidth,
    btn: r(btn), bar: r(bar), form: r(form), panel: panel.hidden ? null : r(panel), chat: r(chat),
    btnRightGapToBar: Math.round(bar.getBoundingClientRect().right - btn.getBoundingClientRect().right),
    btnRightGapToForm: Math.round(form.getBoundingClientRect().right - btn.getBoundingClientRect().right),
    barJustify: cs.justifyContent, btnMarginLeft: getComputedStyle(btn).marginLeft,
    btnRightOfCenter: btn.getBoundingClientRect().left >= (bar.getBoundingClientRect().left + bar.getBoundingClientRect().right) / 2,
    btnBeforeForm: btn.getBoundingClientRect().top < form.getBoundingClientRect().top,
    overflowX: document.documentElement.scrollWidth - window.innerWidth,
    hasOldVoiceBtns: !!q('#voiceMic') && !!q('#voiceRead') && !!q('#composer .send'),
    panelFits: panel.hidden ? null : (panel.getBoundingClientRect().right <= window.innerWidth + 0.5 && panel.getBoundingClientRect().left >= 0),
    panelWidth: panel.hidden ? null : Math.round(panel.getBoundingClientRect().width),
    chatWidth: Math.round(chat.getBoundingClientRect().width),
  };
}"""

with sync_playwright() as p:
    for label, w, h in [("360", 360, 844), ("390", 390, 844), ("412", 412, 844), ("1440", 1440, 900)]:
        rep = {"console": [], "pageerrors": []}
        br = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        bctx = br.new_context(viewport={"width": w, "height": h}, locale="ko-KR")
        pg = bctx.new_page()
        pg.on("console", lambda m: rep["console"].append(m.text[:300]) if m.type == "error" else None)
        pg.on("pageerror", lambda e: rep["pageerrors"].append(str(e)[:300]))
        pg.goto(BASE, wait_until="networkidle", timeout=60000)
        pg.wait_for_timeout(700)
        pg.evaluate("() => document.querySelector('#liveVoiceBtn').scrollIntoView({block:'center'})")
        pg.wait_for_timeout(250)
        rep["closed"] = pg.evaluate(GEOM)
        pg.screenshot(path=f"/workspace/downloads/cs-live-right-{label}-closed.png")
        if label == "390":
            pg.screenshot(path="/workspace/downloads/cs-live-right-390.png")
        pg.click("#liveVoiceBtn")
        pg.wait_for_timeout(1500)
        rep["open"] = pg.evaluate(GEOM)
        rep["openState"] = pg.evaluate("() => ({panelHidden: document.querySelector('#livePanel').hidden, timer: document.querySelector('#liveTimer').textContent, state: document.querySelector('#liveState').textContent, errHidden: document.querySelector('#liveError').hidden})")
        pg.screenshot(path=f"/workspace/downloads/cs-live-right-{label}-open.png")
        pg.click("#liveEndBtn")
        pg.wait_for_timeout(400)
        rep["afterClose"] = pg.evaluate("() => ({panelHidden: document.querySelector('#livePanel').hidden, btnDisabled: document.querySelector('#liveVoiceBtn').disabled, overflowX: document.documentElement.scrollWidth - window.innerWidth})")
        report["views"][label] = rep
        bctx.close(); br.close()
    # 5개국어 버튼 문구 넘침 확인
    br = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
    bctx = br.new_context(viewport={"width": 360, "height": 844}, locale="en-US")
    pg = bctx.new_page()
    pg.goto(BASE, wait_until="networkidle", timeout=60000)
    langs = {}
    for lg in ["ko", "en", "ja", "vi", "zh"]:
        pg.select_option("#langSelect", lg)
        pg.wait_for_timeout(250)
        langs[lg] = pg.evaluate("() => { const b=document.querySelector('#liveVoiceBtn').getBoundingClientRect(); return {btn: document.querySelector('#liveVoiceBtn').innerText.trim(), w: Math.round(b.width), r: Math.round(b.right), fits: b.right <= window.innerWidth + 0.5, overflowX: document.documentElement.scrollWidth - window.innerWidth}; }")
    report["langs360"] = langs
    bctx.close(); br.close()
if srv: srv.shutdown()
print(json.dumps(report, ensure_ascii=False, indent=1))
