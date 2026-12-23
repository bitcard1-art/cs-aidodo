# 라이브 QA — https://cs.aidodo.kr (390×844) 실시간 음성 상담 버튼 → WS 연결 → ready → 응답 자막/오디오 → 종료.
# 가짜 마이크(--use-fake-device-for-media-stream)로 getUserMedia 를 통과시키고, ready 후 텍스트 턴으로 응답을 확인한다.
import os, sys, json, time
os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright

CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
BASE = sys.argv[1] if len(sys.argv) > 1 else "https://cs.aidodo.kr/"
OUT = "/workspace/downloads"
report = {"base": BASE}

with sync_playwright() as p:
    b = p.chromium.launch(
        executable_path=CHROME,
        args=["--no-sandbox", "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream", "--autoplay-policy=no-user-gesture-required"],
    )
    ctx = b.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR", permissions=["microphone"])
    pg = ctx.new_page()
    console_errors, page_errors = [], []
    pg.on("console", lambda m: console_errors.append(m.text[:300]) if m.type == "error" else None)
    pg.on("pageerror", lambda e: page_errors.append(str(e)[:300]))
    pg.goto(BASE, wait_until="networkidle", timeout=60000)
    pg.wait_for_timeout(1000)
    report["initial"] = pg.evaluate("""() => {
      const q = s => document.querySelector(s);
      const btn = q('#liveVoiceBtn');
      return { label: btn.innerText.trim(), overflowX: document.documentElement.scrollWidth - window.innerWidth,
        hasComposerVoice: !!q('#voiceMic') && !!q('#voiceRead') && !!q('#composer .send'), panelHidden: q('#livePanel').hidden };
    }""")
    pg.evaluate("() => document.querySelector('#liveVoiceBtn').scrollIntoView({block:'center'})")
    pg.wait_for_timeout(200)
    pg.click("#liveVoiceBtn")
    # ready 대기 (모델 표시)
    try:
        pg.wait_for_function("() => window.live && live.ready === true", timeout=20000)
    except Exception as e:
        report["ready_error"] = str(e)[:200]
    report["ready"] = pg.evaluate("""() => ({ ready: live.ready, model: live.model, maxSec: live.maxSec, remain: live.remain,
      timer: document.querySelector('#liveTimer').textContent, state: document.querySelector('#liveState').textContent,
      modelText: document.querySelector('#liveModel').textContent, errHidden: document.querySelector('#liveError').hidden,
      err: document.querySelector('#liveError').textContent, hasStream: !!live.stream, hasCapture: !!live.captureProc,
      wsState: live.ws ? live.ws.readyState : -1, overflowX: document.documentElement.scrollWidth - window.innerWidth })""")
    pg.wait_for_timeout(300)
    pg.screenshot(path=f"{OUT}/cs-live-voice-390.png")
    t_before = pg.evaluate("() => document.querySelector('#liveTimer').textContent")
    pg.wait_for_timeout(2600)
    t_after = pg.evaluate("() => document.querySelector('#liveTimer').textContent")
    report["countdown"] = {"before": t_before, "after": t_after, "decreased": t_before != t_after}
    # 텍스트 한 턴으로 응답(자막·오디오) 확인 — 실제 사용자는 마이크 음성으로 같은 경로를 탄다
    if pg.evaluate("() => live.ready === true"):
        pg.evaluate("() => live.ws.send(JSON.stringify({type:'text', text:'안녕하세요, 무엇을 도와주시나요? 짧게 한 문장으로 답해 주세요.'}))")
        try:
            pg.wait_for_function("() => document.querySelectorAll('#liveTranscript .live-line').length > 0 && live.sources.length >= 0 && (document.querySelector('#liveTranscript').innerText.length > 20)", timeout=25000)
            pg.wait_for_timeout(1200)
        except Exception as e:
            report["transcript_wait_error"] = str(e)[:200]
        report["reply"] = pg.evaluate("""() => ({ transcript: document.querySelector('#liveTranscript').innerText.slice(0, 400),
          lines: document.querySelectorAll('#liveTranscript .live-line').length, state: document.querySelector('#liveState').textContent,
          speaking: live.speaking, audioPlayed: !!(live.playCtx), overflowX: document.documentElement.scrollWidth - window.innerWidth })""")
        pg.screenshot(path=f"{OUT}/cs-live-voice-390-active.png")
    # 종료 → 닫기
    pg.click("#liveEndBtn")
    pg.wait_for_timeout(500)
    report["afterEnd"] = pg.evaluate("() => ({ active: live.active, ready: live.ready, state: document.querySelector('#liveState').textContent, endLabel: document.querySelector('#liveEndBtn').textContent, btnDisabled: document.querySelector('#liveVoiceBtn').disabled, overflowX: document.documentElement.scrollWidth - window.innerWidth })")
    pg.click("#liveEndBtn")
    pg.wait_for_timeout(400)
    report["afterClose"] = pg.evaluate("() => ({ panelHidden: document.querySelector('#livePanel').hidden, overflowX: document.documentElement.scrollWidth - window.innerWidth })")
    report["console_errors"] = console_errors
    report["page_errors"] = page_errors
    # 로컬 라이브 상태(마지막 세션)도 확인
    ctx.close(); b.close()

print(json.dumps(report, ensure_ascii=False, indent=1))
