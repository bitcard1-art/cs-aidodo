#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cs.aidodo.kr 중소기업(B2B) 전용 화면 깊이 고도화 검증.

- sample: /sample/?type=corp — B2B 4대 창구 · 기업 지식베이스 · 라우팅·PPR 승인선 · 기업 CS 콘솔 미리보기
- main:   / 기업 B2B 탭 — 같은 4요소 + 멀티테넌트 개통 흐름 + 기업 샘플 열기 폼
- 5개국어(ko/en/ja/vi/zh) · 1440/390 · 콘솔 오류 0 · 매장/공공 회귀 없음 · 하단 로그인 CTA 유지

BASE 미지정: 로컬(http.server + audit API 모의) 검증
BASE=https://cs.aidodo.kr: 라이브 검증
스크린샷: work/cs-aidodo/.qa/corp-deep-20261218-{local|live}/
"""
import json, os, sys, threading, functools, http.server, socketserver, urllib.request, urllib.parse
os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright

CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
ROOT = "/workspace/work/cs-aidodo"
BASE = os.environ.get("BASE")
TAG = "live" if BASE else "local"
OUT = "/workspace/work/cs-aidodo/.qa/corp-deep-20261218-" + TAG
os.makedirs(OUT, exist_ok=True)

def u(s, safe=""):
    return urllib.parse.quote(s, safe=safe)

CORP_Q = ("/sample/?name=%s&url=%s&type=corp&sector=%s&geo=%s&lang=ko"
          % (u("베스트에프에이(주)"), u("http://www.bestfa.co.kr", safe=""), u("제조·정밀가공"), u("창원")))
STORE_Q = ("/sample/?name=%s&type=store&sector=%s&geo=%s&lang=ko" % (u("서울식당"), u("한식"), u("강남구")))
PUB_Q = ("/sample/?name=%s&url=%s&type=public&sector=%s&geo=%s&lang=ko"
         % (u("전주시청"), u("https://www.jeonju.go.kr"), u("공공·지방자치"), u("전북_전주")))

CTA_HREF = "https://kamf.aidodo.kr/?mode=owner"
KO_T = "kamf.aidodo.kr에 로그인해 동의하시면 바로 정상 가동됩니다"
KO_BTN = "kamf.aidodo.kr 로그인·동의하기"

report = {"tag": TAG, "ok": True, "checks": []}

def check(name, cond, detail=""):
    report["checks"].append({"name": name, "pass": bool(cond), "detail": str(detail)[:600]})
    if not cond:
        report["ok"] = False
        print("FAIL", name, str(detail)[:300])
    else:
        print("ok  ", name)

MEASURE = """(rootSel) => {
  const de = document.documentElement;
  const over = Math.max(0, de.scrollWidth - window.innerWidth);
  const root = rootSel ? document.querySelector(rootSel) : document;
  const clipped = [];
  if (root) root.querySelectorAll('*').forEach(n => {
    const st = getComputedStyle(n);
    if (st.display === 'none' || st.visibility === 'hidden') return;
    if (/auto|scroll|hidden/.test(st.overflowX) || st.whiteSpace === 'pre') return;
    const txt = (n.textContent || '').trim();
    if (!txt || n.children.length > 0) return;
    if (n.scrollWidth > n.clientWidth + 1) clipped.push({cls: n.className, sw: n.scrollWidth, cw: n.clientWidth, txt: txt.slice(0, 50)});
  });
  return {over, clipped: clipped.slice(0, 8), innerW: window.innerWidth};
}"""

MOCK_CORP = {
    "ok": True, "at": "2026-12-18T15:00:00Z", "name": "베스트에프에이(주)",
    "resolution": None, "directory_matches": [],
    "kamf_readiness": {"available": False},
    "site": {"checked": True, "url": "https://www.bestfa.co.kr/", "reachable": True, "http_status": 200},
    "score": {"value": 62, "grade": "C", "available": True, "breakdown": [
        {"key": k, "points": 4 if i % 3 else 3, "max": 5, "status": "pass" if i % 3 else "partial"}
        for i, k in enumerate(["robots", "crawler", "sitemap", "llms", "jsonld", "jsonld_entity", "faq", "jsonld_faq",
                               "meta", "og", "title", "description", "h1", "canonical", "body", "contact"])]},
}
MOCK_CORP_CA = {
    "ok": True, "at": "2026-12-18T16:04:17Z", "name": "http://www.bestfa.co.kr",
    "resolution": None, "directory_matches": [],
    "kamf_readiness": None,
    "site": {"checked": True, "url": "http://www.bestfa.co.kr/", "http_status": 403, "reachable": False},
    "score": {"value": None, "grade": None, "available": False, "breakdown": []},
    "company_ai": {
        "available": True, "scenario": "not_consented", "value": 50, "grade": "C",
        "items": [
            {"key": "company_info", "max": 25, "points": 25, "status": "pass"},
            {"key": "consent", "max": 25, "points": 0, "status": "fail"},
            {"key": "ai_center", "max": 25, "points": 0, "status": "fail"},
            {"key": "website", "max": 25, "points": 25, "status": "pass"},
        ],
        "upgrade": {"available": True, "from_value": 50, "to_value": 100,
                    "message": {"ko": "캄프에 로그인·동의(개통)하면 cs.aidodo.kr 기업 전용 AI 고객센터가 바로 열려 50%에서 100%로 올라갑니다."}},
    },
}
MOCK_STORE = {
    "ok": True, "at": "2026-12-18T15:00:00Z", "name": "서울식당",
    "resolution": {"matched": True, "kind": "store", "name": "서울식당", "area": "서울특별시 강남구", "address": "서울특별시 강남구 광평로47길 17"},
    "directory_matches": [],
    "kamf_readiness": {"available": True, "value": 90, "grade": "A", "scenario": "ai_page_open",
                        "ai_page": {"open": True, "status": "open"},
                        "upgrade": {"available": False, "message": {"ko": "사장님 동의(개통) 완료"}},
                        "items": [{"key": k, "status": "pass", "points": 10, "max": 10} for k in
                                  ["store_info", "directory", "consent", "jsonld", "ai_manager", "multilingual_mcp", "menu_service", "website"]]},
    "score": {"value": None, "available": False, "grade": None, "breakdown": []},
}

def serve():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT)
    handler.log_message = lambda *a, **k: None
    httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, "http://127.0.0.1:%d" % port

def fetch(url):
    req = urllib.request.Request(url, headers={"user-agent": "Mozilla/5.0 (cs-corp-verify)"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.status, r.read().decode("utf-8", "replace")

httpd, local_base = serve() if not BASE else (None, None)
base = (BASE or local_base).rstrip("/")

# ── 1) HTTP 200 + 본문 반영 ──────────────────────────────────────────────
for label, q in [("corp", CORP_Q), ("store", STORE_Q), ("public", PUB_Q)]:
    st, body = fetch(base + q)
    check("%s: HTTP 200" % label, st == 200, st)
    check("%s: 하단 CTA 문구·링크 유지" % label,
          KO_T in body and CTA_HREF in body and KO_BTN in body and "500원 체험" not in body)
    check("%s: 기업 전용 섹션·데이터 반영" % label,
          'id="corpDeep"' in body and "CORP_IDS" in body and "B2B 4대 전용 창구" in body)

st_main, main_body = fetch(base + "/")
check("main: HTTP 200", st_main == 200, st_main)
check("main: 기업 B2B 탭·섹션 반영", 'data-view="corp"' in main_body and 'id="view-corp"' in main_body and "CORP_MAIN" in main_body)
check("main: 기업 샘플 연결(/sample/?type=corp)", "/sample/?type=corp" in main_body)
check("main: 콘솔·kamf 연결", "cloud.aidodo.kr/cs/" in main_body and "kamf.aidodo.kr/?mode=owner" in main_body)

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
    ctx = b.new_context(viewport={"width": 1440, "height": 900})
    if not BASE:
        def audit_route(route):
            try:
                body = json.loads(route.request.post_data or "{}")
            except Exception:
                body = {}
            data = MOCK_STORE if body.get("business_type") == "store" else MOCK_CORP
            route.fulfill(status=200, content_type="application/json",
                          headers={"access-control-allow-origin": "*"}, body=json.dumps(data, ensure_ascii=False))
        ctx.route("**/v1/geo/audit*", audit_route)
        ctx.route("**/data/geo-monitor.json*", lambda r: r.fulfill(
            status=200, content_type="application/json", headers={"access-control-allow-origin": "*"},
            body=json.dumps({"generated_at": "2026-12-18T06:00:00+09:00", "sites": []})))
        ctx.route("**/v1/cs/**", lambda r: r.fulfill(status=200, content_type="application/json", headers={"access-control-allow-origin": "*"}, body='{"ok":true}'))
    pg = ctx.new_page()
    errs = []
    pg.on("console", lambda m: errs.append("console.%s: %s" % (m.type, m.text[:200])) if m.type == "error" else None)
    pg.on("pageerror", lambda e: errs.append("pageerror: %s" % str(e)[:200]))

    # ── 2) sample 기업 1440 ────────────────────────────────────────────
    pg.goto(base + CORP_Q, wait_until="load")
    pg.wait_for_timeout(2600 if BASE else 1000)
    if BASE:
        try:
            pg.wait_for_function("() => { var g=document.getElementById('geoSrc'); return g && !g.classList.contains('wait'); }", timeout=20000)
        except Exception:
            pass
        pg.wait_for_timeout(400)
    info = pg.evaluate("""() => ({
      over: document.documentElement.scrollWidth - window.innerWidth,
      deepHidden: document.getElementById('corpDeep').hidden,
      wins: document.querySelectorAll('#b2bWindows .b2b-card').length,
      winNames: Array.from(document.querySelectorAll('#b2bWindows .b2b-card h3')).map(x => x.textContent),
      kb: document.querySelectorAll('#kbList .kb-src').length,
      lanes: document.querySelectorAll('#rtLanes .rt-lane').length,
      rows: document.querySelectorAll('#rtTable .rt-row').length,
      demoBtns: document.querySelectorAll('#rtDemoBtns button').length,
      csTabs: Array.from(document.querySelectorAll('#csTabs .cs-tab')).map(x => x.textContent),
      kpis: document.querySelectorAll('#csBody .cs-kpi').length,
      flow: document.querySelectorAll('#csFlow .cs-flow-steps li').length,
      flowLinks: Array.from(document.querySelectorAll('#csFlow a')).map(x => x.getAttribute('href')),
      benStep: document.getElementById('benStep').textContent,
      ctaH: (document.getElementById('ctaH') || {}).textContent || '',
      ctaLead: (document.getElementById('ctaLead') || {}).textContent || '',
      ctaNext: (document.getElementById('ctaNext') || {}).textContent || '',
      ctaBtn: (document.querySelector('[data-k="ctaBtn"]') || {}).textContent || '',
      applyHref: (document.getElementById('applyBtn') || {}).getAttribute('href'),
      applyTarget: (document.getElementById('applyBtn') || {}).getAttribute('target'),
      bodyText: document.body.innerText,
      quick: Array.from(document.querySelectorAll('#quick .qbtn')).map(x => x.textContent),
      kbMeta: (document.getElementById('kbHostMeta') || {}).textContent || ''
    })""")
    check("corp: 기업 전용 섹션 표시", info["deepHidden"] is False, info["deepHidden"])
    check("corp: B2B 4대 전용 창구 4개", info["wins"] == 4 and all(x in "".join(info["winNames"]) for x in ["제품·기술 사양", "견적·MOQ·납기", "A/S·유지보수", "거래·파트너십"]), info["winNames"])
    check("corp: 지식베이스 소스 5개", info["kb"] == 5, info["kb"])
    check("corp: 라우팅 레인 3 · 규칙 7 · 데모 4", info["lanes"] == 3 and info["rows"] == 7 and info["demoBtns"] == 4, (info["lanes"], info["rows"], info["demoBtns"]))
    check("corp: CS 콘솔 탭 4개(대시보드·인박스·PPR·위젯)", len(info["csTabs"]) == 4 and "예외 승인" in "".join(info["csTabs"]) and "위젯" in "".join(info["csTabs"]), info["csTabs"])
    check("corp: 대시보드 KPI 4 · 개통 흐름 3단계", info["kpis"] == 4 and info["flow"] == 3, (info["kpis"], info["flow"]))
    check("corp: 개통 흐름에 kamf 로그인·콘솔 링크", any("kamf.aidodo.kr/?mode=owner" in (x or "") for x in info["flowLinks"]) and any("cloud.aidodo.kr/cs" in (x or "") for x in info["flowLinks"]), info["flowLinks"])
    check("corp: 하단 CTA 제목 유지", info["ctaH"].strip() == KO_T, info["ctaH"])
    check("corp: 하단 CTA 버튼/링크 유지", info["ctaBtn"].strip() == KO_BTN and info["applyHref"] == CTA_HREF and info["applyTarget"] == "_blank", (info["ctaBtn"], info["applyHref"]))
    check("corp: 하단 CTA 안내 유지", "kamf.aidodo.kr" in info["ctaLead"] and "정상 가동" in info["ctaNext"], (info["ctaLead"], info["ctaNext"]))
    check("corp: 매장용 표현(예약·영업시간·사장님·매장) 없음", not any(w in info["bodyText"] for w in ["영업시간", "예약", "사장님", "매장"]),
          [w for w in ["영업시간", "예약", "사장님", "매장"] if w in info["bodyText"]])
    check("corp: 채팅 빠른 질문 = B2B 4대 창구", len(info["quick"]) == 4 and "견적·MOQ·납기" in "".join(info["quick"]), info["quick"])
    check("corp: 지식베이스 실측 시각 반영", "자동 점검" in info["kbMeta"] and "bestfa.co.kr" in info["kbMeta"], info["kbMeta"])
    check("corp: 1440 가로 넘침 0", info["over"] == 0, info["over"])
    m = pg.evaluate(MEASURE, "#corpDeep")
    check("corp: 1440 텍스트 잘림 0", not m["clipped"], m["clipped"])
    pg.screenshot(path="%s/corp-1440-ko.png" % OUT, full_page=True)

    # ── 3) sample 기업 인터랙션 ───────────────────────────────────────
    pg.click('[data-corp-ask="spec"]'); pg.wait_for_timeout(1100)
    after_ask = pg.evaluate("() => ({msgs: document.querySelectorAll('#chatLog .msg').length, txt: document.querySelector('#chatLog .msg:last-child .bubble').innerText})")
    check("corp: 창구 질문 → 채팅 응답 + 근거 표시", after_ask["msgs"] >= 3 and "근거 ·" in after_ask["txt"] and "AI 24시간" in after_ask["txt"], after_ask["txt"][:160])

    pg.click('#csTabs [data-cstab="inbox"]'); pg.wait_for_timeout(250)
    ib = pg.evaluate("() => ({tks: document.querySelectorAll('#csBody .cs-tk').length, q: (document.querySelector('#csBody .cs-detail .cs-q')||{}).textContent, draft: (document.querySelector('#csBody .cs-draft')||{}).innerText || ''})")
    check("corp: 인박스 4건 + AI 답변 초안", ib["tks"] == 4 and "AI 답변 초안" in ib["draft"] and ib["q"], ib["q"])
    pg.click('#csBody [data-ticket="2"]'); pg.wait_for_timeout(250)
    ib2 = pg.evaluate("() => (document.querySelector('#csBody .cs-detail .cs-q')||{}).textContent")
    check("corp: 티켓 선택 → 상세 전환", ib2 != ib["q"], ib2)

    pg.click('#csTabs [data-cstab="approvals"]'); pg.wait_for_timeout(250)
    ap = pg.evaluate("() => ({btns: Array.from(document.querySelectorAll('#csBody [data-approve]')).map(x => x.textContent), opts: document.querySelectorAll('#pprType option').length, title: (document.querySelector('.cs-appr-card .cs-q')||{}).textContent})")
    check("corp: PPR 예외 승인 — 승인/반려/승인 없이 이관만 3버튼 · 승인 유형 6", len(ap["btns"]) == 3 and ap["opts"] == 6 and ("승인 없이 이관만" in "".join(ap["btns"])), (ap["btns"], ap["opts"]))
    pg.click('#csBody [data-approve="reject"]'); pg.wait_for_timeout(250)
    ap2 = pg.evaluate("() => ({res: (document.querySelector('.cs-result')||{}).textContent || '', hist: document.querySelectorAll('.cs-hist').length})")
    check("corp: 반려 결정 → 결과·승인 이력 기록", "반려" in ap2["res"] and ap2["hist"] == 1, ap2)
    pg.click('#csBody [data-approve="approve"]') if False else None

    pg.click('#csTabs [data-cstab="widget"]'); pg.wait_for_timeout(250)
    wd = pg.evaluate("() => ({snip: (document.getElementById('csSnippet')||{}).textContent || '', copy: (document.querySelector('[data-copy=\"1\"]')||{}).textContent || '', link: (document.querySelector('#csBody .cs-meta code')||{}).textContent || ''})")
    check("corp: 위젯 설치 코드(테넌트 slug·data-lang) · 복사 버튼", "widget.js" in wd["snip"] and "data-tenant=" in wd["snip"] and "data-lang=" in wd["snip"] and wd["copy"], wd["snip"][:120])
    pg.click('#csBody [data-copy="1"]'); pg.wait_for_timeout(200)
    cpy = pg.evaluate("() => (document.querySelector('[data-copy=\"1\"]')||{}).textContent || ''")
    check("corp: 복사 클릭 → 복사됨 표시", "복사" in cpy and cpy != wd["copy"], cpy)

    pg.click('#csTabs [data-cstab="dash"]'); pg.wait_for_timeout(200)
    pg.click('#rtDemoBtns [data-route-demo="3"]'); pg.wait_for_timeout(200)
    rt = pg.evaluate("() => ({hot: (document.querySelector('.rt-lane.is-hot h3')||{}).textContent || '', out: (document.getElementById('rtDemoOut')||{}).innerText || ''})")
    check("corp: 라우팅 데모 → 승인선 하이라이트", "PPR 승인선" in rt["hot"] and "대표" in rt["out"], rt)

    # ── 4) sample 기업 5개국어 · 390 ──────────────────────────────────
    for lang in ["en", "ja", "vi", "zh", "ko"]:
        pg.select_option("#langSelect", lang); pg.wait_for_timeout(350)
        d = pg.evaluate("""() => ({
          lang: document.documentElement.lang,
          over: document.documentElement.scrollWidth - window.innerWidth,
          title: document.getElementById('b2bWinT').textContent,
          wins: document.querySelectorAll('.b2b-card').length,
          kb: document.querySelectorAll('.kb-src').length,
          tabs: document.querySelectorAll('.cs-tab').length
        })""")
        mm = pg.evaluate(MEASURE, "#corpDeep")
        check("corp lang %s: 렌더·넘침 0·잘림 0" % lang,
              d["lang"] == lang and d["wins"] == 4 and d["kb"] == 5 and d["tabs"] == 4 and d["over"] == 0 and not mm["clipped"],
              (d, mm["clipped"][:3]))
        if lang in ("en", "ja", "vi", "zh"):
            check("corp lang %s: 번역 제목 반환" % lang, d["title"] and d["title"] != "B2B 4대 전용 창구", d["title"])
        pg.screenshot(path="%s/corp-lang-%s-1440.png" % (OUT, lang), full_page=True)

    pg.set_viewport_size({"width": 390, "height": 844}); pg.wait_for_timeout(450)
    pg.select_option("#langSelect", "ko"); pg.wait_for_timeout(350)
    m390 = pg.evaluate(MEASURE, "#corpDeep")
    d390 = pg.evaluate("() => ({over: document.documentElement.scrollWidth - window.innerWidth, w: innerWidth})")
    check("corp 390: 가로 넘침 0", d390["over"] == 0, d390["over"])
    check("corp 390: 텍스트 잘림 0", not m390["clipped"], m390["clipped"][:3])
    pg.screenshot(path="%s/corp-390-ko.png" % OUT, full_page=True)
    # 390 인터랙션: 콘솔 탭 전환 후 넘침 확인
    pg.click('#csTabs [data-cstab="approvals"]'); pg.wait_for_timeout(250)
    m390b = pg.evaluate(MEASURE, "#corpDeep")
    check("corp 390 PPR 탭: 넘침·잘림 0", m390b["over"] == 0 and not m390b["clipped"], m390b)
    pg.click('#csTabs [data-cstab="widget"]'); pg.wait_for_timeout(250)
    m390c = pg.evaluate(MEASURE, "#corpDeep")
    check("corp 390 위젯 탭: 넘침·잘림 0", m390c["over"] == 0 and not m390c["clipped"], m390c)
    pg.screenshot(path="%s/corp-390-widget.png" % OUT, full_page=True)

    # ── 4-1) 기업 GEO 준비도(company_ai) — 사이트 403이어도 기업 4항목 실측 표시 ──
    if not BASE:
        ctx_ca = b.new_context(viewport={"width": 1440, "height": 900})
        ctx_ca.route("**/v1/geo/audit*", lambda r: r.fulfill(status=200, content_type="application/json",
                      headers={"access-control-allow-origin": "*"}, body=json.dumps(MOCK_CORP_CA, ensure_ascii=False)))
        ctx_ca.route("**/data/geo-monitor.json*", lambda r: r.fulfill(status=200, content_type="application/json",
                      headers={"access-control-allow-origin": "*"}, body='{"sites":[]}'))
        ca_pg = ctx_ca.new_page()
        ca_errs = []
        ca_pg.on("pageerror", lambda e: ca_errs.append(str(e)[:200]))
        ca_pg.goto(base + CORP_Q, wait_until="load"); ca_pg.wait_for_timeout(900)
        ca = ca_pg.evaluate("""() => ({
          val: document.getElementById('scoreVal').textContent, lvl: document.getElementById('scoreLvl').textContent,
          desc: document.getElementById('scoreDesc').textContent,
          items: document.querySelectorAll('#axes .it').length,
          axesTxt: document.getElementById('axes').innerText,
          note: document.getElementById('geoNote').innerText,
          meta: (document.getElementById('kbHostMeta')||{}).textContent || '',
          over: document.documentElement.scrollWidth - window.innerWidth
        })""")
        check("corp(company_ai): 사이트 403이어도 기업 GEO 준비도 50·C·4항목 표시",
              ca["val"] == "50" and "C등급" in ca["lvl"] and "기업 GEO 준비도 4항목" in ca["desc"] and ca["items"] == 4 and "기업 동의(개통)" in ca["axesTxt"],
              (ca["val"], ca["lvl"], ca["desc"][:60], ca["axesTxt"][:120]))
        check("corp(company_ai): 개통 업그레이드 안내 + 지식베이스 실측 시각 + 넘침 0",
              "100%" in ca["note"] and "자동 점검" in ca["meta"] and ca["over"] == 0, (ca["note"][-80:], ca["meta"]))
        check("corp(company_ai): 오류 0", not ca_errs, ca_errs[:3])
        ca_pg.screenshot(path="%s/corp-company-ai-1440-ko.png" % OUT, full_page=True)
        ctx_ca.close()

    # ── 5) store / public 회귀 ────────────────────────────────────────
    pg.set_viewport_size({"width": 1440, "height": 900})
    for label, q in [("store", STORE_Q), ("public", PUB_Q)]:
        pg.goto(base + q, wait_until="load"); pg.wait_for_timeout(2200 if BASE else 800)
        d = pg.evaluate("""() => ({
          over: document.documentElement.scrollWidth - window.innerWidth,
          deepHidden: document.getElementById('corpDeep').hidden,
          benStep: document.getElementById('benStep').textContent,
          ctaH: document.getElementById('ctaH').textContent,
          btn: document.querySelector('[data-k="ctaBtn"]').textContent,
          apply: document.getElementById('applyBtn').getAttribute('href'),
          wins: document.querySelectorAll('#b2bWindows .b2b-card').length
        })""")
        check("%s: 기업 전용 섹션 숨김 · 번호 3 유지" % label, d["deepHidden"] is True and d["benStep"] == "3", (d["deepHidden"], d["benStep"]))
        check("%s: CTA 유지 · 넘침 0" % label, d["ctaH"].strip() == KO_T and d["btn"].strip() == KO_BTN and d["apply"] == CTA_HREF and d["over"] == 0, d["ctaH"])
        pg.screenshot(path="%s/%s-1440-regress.png" % (OUT, label), full_page=True)

    # ── 6) main 기업 B2B 화면 — 2026-12-18 ☰ 사이드 메뉴(드로어)로 전환 ──
    pg.goto(base + "/", wait_until="load"); pg.wait_for_timeout(1800 if BASE else 700)
    pg.click("[data-rail-open]"); pg.wait_for_timeout(300)
    check("main: ☰ 로 사이드 메뉴 열림", pg.evaluate("() => document.body.classList.contains('rail-open') && document.getElementById('csRail').getBoundingClientRect().left === 0"), "csRail")
    pg.click('.cs-rail [data-rail-view="corp"]'); pg.wait_for_timeout(500)
    md = pg.evaluate("""() => ({
      active: document.querySelector('.view.active').id,
      over: document.documentElement.scrollWidth - window.innerWidth,
      wins: document.querySelectorAll('#cmWins .cm-win').length,
      kb: document.querySelectorAll('#cmKbList .cm-kb-src').length,
      lanes: document.querySelectorAll('#cmLanes .cm-lane').length,
      rows: document.querySelectorAll('#cmRtTable .cm-row').length,
      tabs: document.querySelectorAll('#cmTabs .cm-tab').length,
      kpis: document.querySelectorAll('#cmBody .cm-kpi').length,
      flow: document.querySelectorAll('#cmFlow .cm-flow-steps li').length,
      sample: document.getElementById('cmSampleLink').getAttribute('href'),
      desc: document.getElementById('cmTitle').textContent
    })""")
    check("main corp: 탭 전환 → view-corp 활성", md["active"] == "view-corp" and "B2B" in md["desc"], md["desc"])
    check("main corp: 4대 창구·지식베이스·라우팅·콘솔 구성", md["wins"] == 4 and md["kb"] == 5 and md["lanes"] == 3 and md["rows"] == 7 and md["tabs"] == 4 and md["kpis"] == 4 and md["flow"] == 3, md)
    check("main corp: 샘플 링크에 type=corp + 회사 정보", "type=corp" in md["sample"] and "bestfa" in md["sample"], md["sample"][:160])
    check("main corp: 1440 넘침 0", md["over"] == 0, md["over"])
    mm = pg.evaluate(MEASURE, "#view-corp")
    check("main corp: 1440 텍스트 잘림 0", not mm["clipped"], mm["clipped"][:3])
    pg.screenshot(path="%s/main-corp-1440-ko.png" % OUT, full_page=True)

    pg.click('#cmTabs [data-cm-tab="approvals"]'); pg.wait_for_timeout(250)
    ma = pg.evaluate("() => ({btns: Array.from(document.querySelectorAll('#cmBody [data-cm-approve]')).map(x => x.textContent), opts: document.querySelectorAll('#cmPprType option').length})")
    check("main corp: PPR 예외 승인 3버튼·유형 6", len(ma["btns"]) == 3 and ma["opts"] == 6, ma)
    pg.click('#cmBody [data-cm-approve="handoff"]'); pg.wait_for_timeout(250)
    mr = pg.evaluate("() => (document.querySelector('#cmBody .cm-result')||{}).textContent || ''")
    check("main corp: 승인 없이 이관만 → 결과 표시", "이관" in mr, mr[:120])
    pg.click('#cmTabs [data-cm-tab="widget"]'); pg.wait_for_timeout(250)
    mw = pg.evaluate("() => (document.getElementById('cmSnippet')||{}).textContent || ''")
    check("main corp: 위젯 설치 코드 표시", "widget.js" in mw and "data-tenant=" in mw, mw[:120])
    pg.click('#cmTabs [data-cm-tab="dash"]'); pg.wait_for_timeout(200)
    pg.click('#cmDemoBtns [data-cm-demo="2"]'); pg.wait_for_timeout(200)
    mrt = pg.evaluate("() => (document.querySelector('.cm-lane.is-hot h4')||{}).textContent || ''")
    check("main corp: 라우팅 데모 하이라이트", "담당자 이관" in mrt, mrt)

    for lang in ["en", "ja", "vi", "zh", "ko"]:
        pg.select_option("#langSelect", lang); pg.wait_for_timeout(350)
        d = pg.evaluate("() => ({lang: document.documentElement.lang, over: document.documentElement.scrollWidth - window.innerWidth, title: document.getElementById('cmTitle').textContent})")
        mm = pg.evaluate(MEASURE, "#view-corp")
        check("main corp lang %s: 번역·넘침 0·잘림 0" % lang, d["lang"] == lang and d["over"] == 0 and not mm["clipped"] and bool(d["title"]), (d, mm["clipped"][:3]))
        pg.screenshot(path="%s/main-corp-1440-%s.png" % (OUT, lang), full_page=True)

    pg.set_viewport_size({"width": 390, "height": 844}); pg.wait_for_timeout(450)
    m390 = pg.evaluate(MEASURE, "#view-corp")
    d390 = pg.evaluate("() => ({over: document.documentElement.scrollWidth - window.innerWidth, active: document.querySelector('.view.active').id})")
    check("main corp 390: 넘침 0·잘림 0", d390["over"] == 0 and not m390["clipped"] and d390["active"] == "view-corp", (d390, m390["clipped"][:3]))
    pg.screenshot(path="%s/main-corp-390-ko.png" % OUT, full_page=True)

    # ── 7) main 상담 화면 회귀 — ☰ 드로어로 전환 ─────────────────────
    pg.set_viewport_size({"width": 1440, "height": 900})
    pg.click("[data-rail-open]"); pg.wait_for_timeout(300)
    pg.click('.cs-rail [data-rail-view="consult"]'); pg.wait_for_timeout(300)
    c = pg.evaluate("() => ({active: document.querySelector('.view.active').id, over: document.documentElement.scrollWidth - window.innerWidth, log: !!document.getElementById('chatLog'), railOpen: document.body.classList.contains('rail-open')})")
    check("main: 상담 화면 회귀 없음 · 드로어 닫힘", c["active"] == "view-consult" and c["over"] == 0 and c["log"] and c["railOpen"] is False, c)

    check("콘솔·페이지 오류 0", len(errs) == 0, errs[:5])
    b.close()

json.dump(report, open("%s/report.json" % OUT, "w"), ensure_ascii=False, indent=1)
passed = sum(1 for c in report["checks"] if c["pass"])
print("\n%s %d/%d  (%s)" % ("OK" if report["ok"] else "FAILED", passed, len(report["checks"]), OUT))
sys.exit(0 if report["ok"] else 1)
