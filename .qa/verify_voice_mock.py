import os, sys, json
os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright

CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8901/"
OUT = "/workspace/downloads"

INIT = r"""
(() => {
  window.__sr = null;
  window.__spoken = [];
  window.__cancelled = 0;
  class FakeSR {
    constructor(){ window.__sr = this; this.lang=''; this.interimResults=false; this.continuous=false; }
    start(){ setTimeout(()=>{ if(this.onstart) this.onstart(); }, 60); }
    stop(){ if(this.onend) this.onend(); }
    abort(){ if(this.onend) this.onend(); }
  }
  window.SpeechRecognition = FakeSR;
  window.webkitSpeechRecognition = FakeSR;
  try {
    const sp = window.speechSynthesis;
    sp.speak = function(u){ window.__spoken.push({text:u.text, lang:u.lang}); if(u.onstart) u.onstart(); };
    sp.cancel = function(){ window.__cancelled++; };
  } catch(e){}
})();
"""

def result_event(transcript, is_final=True):
    return "(() => { const res = [[{transcript: %s}]]; res[0].isFinal = %s; window.__sr.onresult({resultIndex:0, results:res}); })()" % (json.dumps(transcript), "true" if is_final else "false")

rep = {}
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
    ctx = b.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR")
    ctx.add_init_script(INIT)
    pg = ctx.new_page()
    errs, perrs = [], []
    pg.on("console", lambda m: errs.append(m.text[:200]) if m.type == "error" else None)
    pg.on("pageerror", lambda e: perrs.append(str(e)[:200]))
    # Mock chat API response
    def handle(route):
        route.fulfill(status=200, content_type="application/json", body=json.dumps({
            "agent": {"id": "manager", "num": "00"},
            "reply": {"paragraphs": [{"type": "p", "text": "안녕하세요, 테스트 답변입니다."}, {"type": "li", "text": "첫째 항목"}], "next_question": "무엇을 도와드릴까요?"},
            "recommended_platforms": [],
            "intent": {"category": "기타 문의", "needs_owner_approval": False}
        }, ensure_ascii=False))
    pg.route("**/v1/cs/chat", handle)
    pg.goto(BASE, wait_until="networkidle", timeout=60000)
    pg.wait_for_timeout(600)

    # 1) mic start → listening UI
    pg.click("#voiceMic"); pg.wait_for_timeout(200)
    rep["listening"] = pg.evaluate("() => ({pressed:document.querySelector('#voiceMic').getAttribute('aria-pressed'), title:document.querySelector('#voiceMic').title, status:document.querySelector('#voiceStatus').innerText.trim(), hidden:document.querySelector('#voiceStatus').hidden, lang:window.__sr.lang})")
    # 2) interim + final result → fills textarea
    pg.evaluate(result_event("안녕하세요 반가워요", False)); pg.wait_for_timeout(100)
    rep["interim_val"] = pg.eval_on_selector("#chatInput", "el => el.value")
    pg.evaluate(result_event("안녕하세요 반가워요", True)); pg.wait_for_timeout(100)
    pg.evaluate("() => window.__sr.onend()"); pg.wait_for_timeout(200)
    rep["after_result"] = pg.evaluate("() => ({val:document.querySelector('#chatInput').value, status:document.querySelector('#voiceStatus').innerText.trim(), cls:document.querySelector('#voiceStatus').className, pressed:document.querySelector('#voiceMic').getAttribute('aria-pressed')})")

    # 3) click mic to start, click again to stop
    pg.click("#voiceMic"); pg.wait_for_timeout(150)
    pg.click("#voiceMic"); pg.wait_for_timeout(200)
    rep["stop_toggle"] = pg.evaluate("() => ({pressed:document.querySelector('#voiceMic').getAttribute('aria-pressed'), status:document.querySelector('#voiceStatus').innerText.trim()})")

    # 4) error: not-allowed
    pg.click("#voiceMic"); pg.wait_for_timeout(120)
    pg.evaluate("() => window.__sr.onerror({error:'not-allowed'})"); pg.evaluate("() => window.__sr.onend()"); pg.wait_for_timeout(150)
    rep["err_denied"] = pg.evaluate("() => ({status:document.querySelector('#voiceStatus').innerText.trim(), cls:document.querySelector('#voiceStatus').className, pressed:document.querySelector('#voiceMic').getAttribute('aria-pressed')})")

    # 5) error: no-speech
    pg.click("#voiceMic"); pg.wait_for_timeout(120)
    pg.evaluate("() => window.__sr.onerror({error:'no-speech'})"); pg.evaluate("() => window.__sr.onend()"); pg.wait_for_timeout(150)
    rep["err_nospeech"] = pg.evaluate("() => ({status:document.querySelector('#voiceStatus').innerText.trim(), cls:document.querySelector('#voiceStatus').className})")

    # 6) unsupported browser
    pg.evaluate("() => { window.SpeechRecognition = undefined; window.webkitSpeechRecognition = undefined; }")
    pg.click("#voiceMic"); pg.wait_for_timeout(200)
    rep["unsupported"] = pg.evaluate("() => ({status:document.querySelector('#voiceStatus').innerText.trim(), cls:document.querySelector('#voiceStatus').className})")

    # 7) read aloud: ON → speaks last answer, then send message → auto speaks new answer
    pg.evaluate("() => { window.__spoken=[]; }")
    pg.click("#voiceRead"); pg.wait_for_timeout(200)
    rep["read_on_state"] = pg.evaluate("() => ({pressed:document.querySelector('#voiceRead').getAttribute('aria-pressed'), spoken:window.__spoken.slice(), status:document.querySelector('#voiceStatus').innerText.trim()})")
    pg.fill("#chatInput", "")
    pg.fill("#chatInput", "안녕하세요")
    pg.click("#composer .send"); pg.wait_for_timeout(700)
    rep["after_send"] = pg.evaluate("() => ({spoken:window.__spoken.slice(), botBubble:document.querySelectorAll('#chatLog .msg.bot .bubble').length, lastBot: (document.querySelector('#chatLog .msg.bot:last-child .bubble')||{}).innerText||'', status:document.querySelector('#voiceStatus').innerText.trim()})")
    # language switch → user turns OFF
    pg.click("#voiceRead"); pg.wait_for_timeout(150)
    rep["read_off_state"] = pg.evaluate("() => ({pressed:document.querySelector('#voiceRead').getAttribute('aria-pressed'), cancelled:window.__cancelled})")

    # 8) language-specific recognition lang (en)
    pg.select_option("#langSelect", "en"); pg.wait_for_timeout(400)
    pg.evaluate("() => { class FakeSR2 { constructor(){ window.__sr=this; } start(){ setTimeout(()=>this.onstart&&this.onstart(),30); } stop(){ this.onend&&this.onend(); } } window.SpeechRecognition = FakeSR2; }")
    pg.click("#voiceMic"); pg.wait_for_timeout(150)
    rep["en_lang"] = pg.evaluate("() => ({lang:window.__sr.lang, title:document.querySelector('#voiceMic').title})")
    pg.click("#voiceMic"); pg.wait_for_timeout(150)

    # 9) 390 screenshot scrolled to composer (buttons visible)
    pg.select_option("#langSelect", "ko"); pg.wait_for_timeout(300)
    pg.evaluate("() => document.querySelector('#composer').scrollIntoView({block:'center'})")
    pg.wait_for_timeout(300)
    pg.screenshot(path=f"{OUT}/cs-voice-btn-390.png")
    pg.locator("#composer").screenshot(path=f"{OUT}/cs-voice-composer-390.png")
    rep["final_overflow"] = pg.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
    rep["console_errors"] = errs; rep["page_errors"] = perrs
    ctx.close(); b.close()

print(json.dumps(rep, ensure_ascii=False, indent=1))
