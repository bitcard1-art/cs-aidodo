import os, sys, json
os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright

CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8901/"
LIVE = BASE.startswith("https://")
TAG = sys.argv[2] if len(sys.argv) > 2 else ("live" if LIVE else "local")
OUT = "/workspace/downloads"

MOCK = {
    "agent": {"id": "cloud", "num": "04"},
    "intent": {"category": "가격 관심", "needs_owner_approval": False},
    "recommended_platforms": [
        {"code": "cloud", "agent_id": "cloud", "name": "AX Cloud", "dom": "cloud.aidodo.kr",
         "reason": "AI 직원 도입 · 기능 · 가격 · 기술지원 담당 — 배정된 에이전트입니다."}
    ],
    "reply": {
        "paragraphs": [
            {"type": "p", "text": "Cloud 상품은 고객사 테넌트에 AI 직원을 배치해 승인선 안에서 업무를 자동화하며, 구체적인 가격과 견적은 도입 범위에 따라 달라 대표 최종 승인을 거쳐 안내해 드립니다."},
            {"type": "li", "text": "승인선 안에서 안전한 업무 자동화"},
            {"type": "li", "text": "고객사 테넌트 맞춤형 AI 직원 배치"},
            {"type": "li", "text": "도입 범위에 따른 맞춤 견적 적용"},
        ],
        "price": {
            "title": "AX Cloud 요금 (사이트 공개 표기)",
            "text": "Starter 초기 세팅비 300만 원대 + 월 150만 원(월 1,500건 포함, 초과 건당 800원) · Pro 세팅비 500만 원대 + 월 300만 원대(월 4,000건, 초과 건당 600원) · 4주 파일럿 500만 원대 (모두 VAT 별도)",
        },
        "price_note": "표시 금액은 각 사이트 공개 표기 기준이며 부가세 별도·확정 견적이 아닙니다. 조건을 확인한 뒤 견적을 안내드립니다.",
        "next_question": "AI 직원을 도입하시려는 업무 목적이나 필요한 기능이 무엇인가요?",
        "follow_up": "요금 안내 후 조건을 확인해 견적 절차로 연결합니다.",
    },
}

# 스트레스: 아주 긴 무공백 URL/문자열이 와도 넘치지 않아야 한다.
STRESS = json.loads(json.dumps(MOCK))
STRESS["reply"]["paragraphs"][0]["text"] = "Cloud 상품 안내 " + "https://cloud.aidodo.kr/pricing/enterprise-module-" + "x" * 180 + " 끝"
STRESS["reply"]["price"]["text"] = "Starter " + "가" * 120

MEASURE = """() => {
  const vw = window.innerWidth;
  const r = el => { const b = el.getBoundingClientRect(); return {l:Math.round(b.left*10)/10, r:Math.round(b.right*10)/10, w:Math.round(b.width*10)/10}; };
  const q = s => document.querySelector(s);
  const msgs = [...document.querySelectorAll('#chatLog .msg')];
  const bots = msgs.filter(m => m.classList.contains('bot'));
  const last = bots[bots.length-1];
  const bub = last.querySelector('.bubble');
  const parts = {};
  for (const sel of ['.price-box', '.price-box p', '.price-note', '.next-q', '.follow-up', '.msg-actions']) {
    const el = last.querySelector(sel); if (el) parts[sel] = {...r(el), sw: el.scrollWidth, cw: el.clientWidth, over: Math.max(0, el.getBoundingClientRect().right - vw)};
  }
  const msgOver = msgs.map(m => Math.max(0, Math.round((m.getBoundingClientRect().right - vw)*10)/10));
  const bubOver = bots.map(m => Math.max(0, Math.round((m.querySelector('.bubble').getBoundingClientRect().right - vw)*10)/10));
  const mic = q('#voiceMic'), rd = q('#voiceRead'), send = q('#composer .send'), ta = q('#chatInput');
  return {
    vw, docSW: document.documentElement.scrollWidth, docOver: document.documentElement.scrollWidth - vw,
    docCW: document.documentElement.clientWidth,
    msgOverMax: Math.max(0, ...msgOver), bubOverMax: Math.max(0, ...bubOver),
    lastMsg: r(last), lastBub: {...r(bub), sw: bub.scrollWidth, cw: bub.clientWidth, over: Math.round((bub.getBoundingClientRect().right - vw)*10)/10},
    parts,
    whoLabels: [...new Set(bots.map(m => (m.querySelector('.who')||{}).textContent))],
    recCardsInConsult: document.querySelectorAll('#chatLog .rec-cards, #chatLog .rec-card').length,
    chatHasInternal: /Cloud 상담 AI|고도리|도리\\(Dori\\)|도도\\(Dodo\\)|배정된 에이전트|AX Cloud와 대화/.test(q('#chatLog').innerText),
    bubbleText: bub.innerText.slice(0, 400),
    msgActions: [...last.querySelectorAll('.msg-actions .btn')].map(b => b.innerText.trim()),
    brandHeader: q('#agentName').textContent + ' / ' + q('#agentScope').textContent,
    sessAgent: q('#sessAgent').textContent,
    voice: {mic: r(mic), read: r(rd), send: r(send), ta: r(ta),
      inViewport: mic.getBoundingClientRect().right <= vw + 0.5 && rd.getBoundingClientRect().right <= vw + 0.5 && send.getBoundingClientRect().right <= vw + 0.5,
      order: mic.getBoundingClientRect().left < rd.getBoundingClientRect().left && rd.getBoundingClientRect().right <= send.getBoundingClientRect().left + 1,
      labels: [mic.innerText.trim(), rd.innerText.trim(), send.innerText.trim()]},
    overflowEls: [...document.querySelectorAll('body *')].filter(e => { const b=e.getBoundingClientRect(); return b.width>0 && b.right > vw + 0.5; }).slice(0,10).map(e => e.tagName+'.'+(e.className&&e.className.toString().slice(0,30))+' r='+Math.round(e.getBoundingClientRect().right))
  };
}"""

def run(pg, body, wait_text=None):
    pg.goto(BASE, wait_until="networkidle", timeout=60000)
    pg.wait_for_timeout(900)
    before = pg.evaluate("() => document.querySelectorAll('#chatLog .msg').length")
    pg.fill("#chatInput", "AI 직원 가격이 얼마인가요?")
    pg.click("#composer .send")
    pg.wait_for_function("(n) => { const m=document.querySelectorAll('#chatLog .msg'); return (window.state ? !state.sending : true) && m.length >= n + 2 && document.querySelectorAll('#chatLog .msg.bot .bubble .msg-actions').length > 0; }", arg=before, timeout=90000)
    pg.wait_for_timeout(800)

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
    report = {"base": BASE, "views": {}}
    for w, h in [(360, 800), (390, 844)]:
        ctx = b.new_context(viewport={"width": w, "height": h}, locale="ko-KR")
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
        if not LIVE:
            pg.route("**/v1/cs/chat", lambda route: route.fulfill(status=200, content_type="application/json", body=json.dumps(MOCK, ensure_ascii=False)))
        run(pg, w)
        m = pg.evaluate(MEASURE)
        m["pageerrors"] = errs
        # full page scroll so the answer bubble is in view, then capture
        pg.evaluate("() => { const b=document.querySelectorAll('#chatLog .msg.bot .bubble'); if (b.length) b[b.length-1].scrollIntoView({block:'start'}); }")
        pg.wait_for_timeout(300)
        shot = f"{OUT}/cs-mobile-reply-fixed-{w}.png" if LIVE else f"{OUT}/cs-mobile-reply-fixed-{w}-{TAG}.png"
        pg.screenshot(path=shot)
        m["shot"] = shot
        report["views"][str(w)] = m
        ctx.close()
    # stress (local mock only): extreme unbreakable text
    if not LIVE:
        ctx = b.new_context(viewport={"width": 360, "height": 800}, locale="ko-KR")
        pg = ctx.new_page()
        pg.route("**/v1/cs/chat", lambda route: route.fulfill(status=200, content_type="application/json", body=json.dumps(STRESS, ensure_ascii=False)))
        run(pg, 360)
        ms = pg.evaluate(MEASURE)
        report["stress360"] = {"docOver": ms["docOver"], "bubOverMax": ms["bubOverMax"], "msgOverMax": ms["msgOverMax"], "lastBub": ms["lastBub"], "overflowEls": ms["overflowEls"]}
        ctx.close()
    b.close()
print(json.dumps(report, ensure_ascii=False, indent=1))
