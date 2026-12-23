import os, sys, json, subprocess, time
os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright

CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
ROOT = "/workspace/work/cs-aidodo"
BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8901/"
OUT = "/workspace/downloads"
live = BASE.startswith("https://")

report = {"base": BASE, "views": {}}

def probe(pg, label, shot):
    rep = {"console": [], "pageerrors": []}
    pg.on("console", lambda m: rep["console"].append(m.text[:300]) if m.type == "error" else None)
    pg.on("pageerror", lambda e: rep["pageerrors"].append(str(e)[:300]))
    pg.goto(BASE, wait_until="networkidle", timeout=60000)
    pg.wait_for_timeout(1200)
    geom = pg.evaluate("""() => {
      const q = s => document.querySelector(s);
      const r = el => { const b = el.getBoundingClientRect(); return {l:Math.round(b.left),r:Math.round(b.right),t:Math.round(b.top),b:Math.round(b.bottom),w:Math.round(b.width),h:Math.round(b.height)}; };
      const mic=q('#voiceMic'), rd=q('#voiceRead'), send=q('#composer .send'), ta=q('#chatInput'), form=q('#composer');
      return {
        mic:r(mic), read:r(rd), send:r(send), ta:r(ta), form:r(form),
        order: mic.getBoundingClientRect().left < rd.getBoundingClientRect().left && rd.getBoundingClientRect().right <= send.getBoundingClientRect().left + 1,
        micLabel: mic.innerText.trim(), readLabel: rd.innerText.trim(),
        micTitle: mic.title, readTitle: rd.title,
        micAria: mic.getAttribute('aria-label'), readAria: rd.getAttribute('aria-label'),
        scrollW: document.documentElement.scrollWidth, innerW: window.innerWidth,
        overflowX: document.documentElement.scrollWidth - window.innerWidth,
        micInForm: form.contains(mic) && form.contains(rd),
        micVisible: mic.getBoundingClientRect().width > 0 && mic.getBoundingClientRect().right <= window.innerWidth + 0.5
      };
    }""")
    rep["geom"] = geom
    pg.evaluate("() => { const c=document.querySelector('#composer'); if(c) c.scrollIntoView({block:'center'}); }")
    pg.wait_for_timeout(250)
    pg.screenshot(path=f"{OUT}/{shot}")
    # element captures for close inspection
    try:
        pg.locator("#composer").screenshot(path=f"{OUT}/cs-voice-composer-{label}.png")
    except Exception as e:
        rep["shot_err"] = str(e)[:200]
    # mic click behavior (headless has no speech service; must always show a visible message)
    pg.click("#voiceMic")
    pg.wait_for_timeout(900)
    rep["micState1"] = pg.evaluate("""() => { const s=document.querySelector('#voiceStatus'), m=document.querySelector('#voiceMic'); return {hidden:s.hidden, cls:s.className, text:s.innerText.trim(), pressed:m.getAttribute('aria-pressed'), title:m.title}; }""")
    pg.wait_for_timeout(2500)
    rep["micState2"] = pg.evaluate("""() => { const s=document.querySelector('#voiceStatus'), m=document.querySelector('#voiceMic'); return {hidden:s.hidden, cls:s.className, text:s.innerText.trim(), pressed:m.getAttribute('aria-pressed')}; }""")
    # read toggle
    sup = pg.evaluate("() => ({synth: 'speechSynthesis' in window, sr: !!(window.SpeechRecognition||window.webkitSpeechRecognition)})")
    rep["support"] = sup
    pg.click("#voiceRead")
    pg.wait_for_timeout(500)
    rep["readOn"] = pg.evaluate("""() => { const b=document.querySelector('#voiceRead'); return {pressed:b.getAttribute('aria-pressed'), bg:getComputedStyle(b).backgroundColor, aria:b.getAttribute('aria-label')}; }""")
    pg.locator("#composer").screenshot(path=f"{OUT}/cs-voice-composer-{label}-on.png") if not live else None
    pg.click("#voiceRead")
    pg.wait_for_timeout(300)
    rep["readOff"] = pg.evaluate("""() => { const b=document.querySelector('#voiceRead'); return {pressed:b.getAttribute('aria-pressed'), bg:getComputedStyle(b).backgroundColor}; }""")
    rep["overflowX_after"] = pg.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
    report["views"][label] = rep
    pg.close()

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
    for label, w, h, shot in [("390", 390, 844, "cs-voice-btn-390.png"), ("1440", 1440, 950, "cs-voice-btn-1440.png")]:
        ctx = b.new_context(viewport={"width": w, "height": h}, locale="ko-KR")
        pg = ctx.new_page()
        probe(pg, label, shot)
        ctx.close()
    # language check: en/ja/vi/zh labels on 390
    ctx = b.new_context(viewport={"width": 390, "height": 844}, locale="en-US")
    pg = ctx.new_page()
    langs = {}
    pg.goto(BASE, wait_until="networkidle", timeout=60000)
    for lg in ["ko", "en", "ja", "vi", "zh"]:
        pg.select_option("#langSelect", lg)
        pg.wait_for_timeout(350)
        langs[lg] = pg.evaluate("() => ({mic:document.querySelector('#voiceMic').title, read:document.querySelector('#voiceRead').title, micAria:document.querySelector('#voiceMic').getAttribute('aria-label'), readAria:document.querySelector('#voiceRead').getAttribute('aria-label'), scrollX:document.documentElement.scrollWidth-window.innerWidth})")
    report["langs"] = langs
    ctx.close()
    b.close()

print(json.dumps(report, ensure_ascii=False, indent=1))
