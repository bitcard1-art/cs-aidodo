# 실시간 음성 상담 버튼·패널 로컬 QA (390×844 · 1440×950) — 세션 소비 없이 레이아웃/문구/오류 표시만 확인.
import os, sys, json, subprocess, time, threading, functools, http.server, socketserver
os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright

CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
ROOT = "/workspace/work/cs-aidodo"
PORT = 8911
Handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT)
class Q(socketserver.TCPServer):
    allow_reuse_address = True
srv = Q(("127.0.0.1", PORT), Handler)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{PORT}/"

report = {"base": BASE, "views": {}}

def probe(p, label, w, h):
    rep = {"console": [], "pageerrors": []}
    ctx = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
    bctx = ctx.new_context(viewport={"width": w, "height": h}, locale="ko-KR")
    pg = bctx.new_page()
    pg.on("console", lambda m: rep["console"].append(m.text[:300]) if m.type == "error" else None)
    pg.on("pageerror", lambda e: rep["pageerrors"].append(str(e)[:300]))
    pg.goto(BASE, wait_until="networkidle", timeout=60000)
    pg.wait_for_timeout(800)
    rep["geom"] = pg.evaluate("""() => {
      const q = s => document.querySelector(s);
      const r = el => { const b = el.getBoundingClientRect(); return {l:Math.round(b.left), r:Math.round(b.right), t:Math.round(b.top), b:Math.round(b.bottom), w:Math.round(b.width), h:Math.round(b.height)}; };
      const btn = q('#liveVoiceBtn'), form = q('#composer'), panel = q('#livePanel');
      return {
        btn: r(btn), form: r(form), btnLabel: btn.innerText.trim(), btnVisible: btn.getBoundingClientRect().width > 0 && btn.getBoundingClientRect().right <= window.innerWidth + 0.5,
        btnDisabled: btn.disabled, panelHidden: panel.hidden,
        btnBeforeForm: btn.getBoundingClientRect().top < form.getBoundingClientRect().top,
        overflowX: document.documentElement.scrollWidth - window.innerWidth,
        scrollW: document.documentElement.scrollWidth, innerW: window.innerWidth,
        hasOldVoiceBtns: !!q('#voiceMic') && !!q('#voiceRead') && !!q('#composer .send'),
        oldVoiceOrder: (() => { const m=q('#voiceMic').getBoundingClientRect(), rd=q('#voiceRead').getBoundingClientRect(), s=q('#composer .send').getBoundingClientRect(); return m.left < rd.left && rd.right <= s.left + 1; })()
      };
    }""")
    pg.evaluate("() => { const c=document.querySelector('#liveVoiceBtn'); if(c) c.scrollIntoView({block:'center'}); }")
    pg.wait_for_timeout(250)
    pg.screenshot(path=f"/workspace/downloads/cs-live-voice-{label}-closed.png")
    # 열기: 헤드리스에는 마이크 장치가 없으므로 getUserMedia 가 거부 → 정직한 오류 문구가 패널에 보여야 한다(WS 세션 소비 없음)
    pg.click("#liveVoiceBtn")
    pg.wait_for_timeout(1600)
    rep["afterClick"] = pg.evaluate("""() => {
      const q = s => document.querySelector(s);
      return { panelHidden: q('#livePanel').hidden, timer: q('#liveTimer').textContent, state: q('#liveState').textContent,
        errHidden: q('#liveError').hidden, err: q('#liveError').textContent, model: q('#liveModel').textContent,
        endLabel: q('#liveEndBtn').textContent, btnDisabled: q('#liveVoiceBtn').disabled,
        overflowX: document.documentElement.scrollWidth - window.innerWidth };
    }""")
    pg.screenshot(path=f"/workspace/downloads/cs-live-voice-{label}-panel.png")
    # 닫기
    pg.click("#liveEndBtn")
    pg.wait_for_timeout(400)
    rep["afterClose"] = pg.evaluate("() => ({ panelHidden: document.querySelector('#livePanel').hidden, btnDisabled: document.querySelector('#liveVoiceBtn').disabled, overflowX: document.documentElement.scrollWidth - window.innerWidth })")
    report["views"][label] = rep
    bctx.close(); ctx.close()

with sync_playwright() as p:
    for label, w, h in [("390", 390, 844), ("1440", 1440, 950)]:
        probe(p, label, w, h)
    # 5개국어 버튼 문구
    ctx = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
    bctx = ctx.new_context(viewport={"width": 390, "height": 844}, locale="en-US")
    pg = bctx.new_page()
    pg.goto(BASE, wait_until="networkidle", timeout=60000)
    langs = {}
    for lg in ["ko", "en", "ja", "vi", "zh"]:
        pg.select_option("#langSelect", lg)
        pg.wait_for_timeout(250)
        langs[lg] = pg.evaluate("() => ({btn: document.querySelector('#liveVoiceBtn').innerText.trim(), test: document.querySelector('#liveTestBadge').textContent, sub: document.querySelector('#liveSub').textContent, overflowX: document.documentElement.scrollWidth - window.innerWidth})")
    report["langs"] = langs
    bctx.close(); ctx.close()
srv.shutdown()
print(json.dumps(report, ensure_ascii=False, indent=1))
