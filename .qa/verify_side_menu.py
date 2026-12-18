#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cs.aidodo.kr ☰ 사이드 메뉴(드로어) 정리 검증 — 2026-12-18.

- main `/`      : 상단 탭 제거 · ☰ 단일 바(390 1줄) · 드로어 열기/닫기/이동 · 5개국어
- sample `/sample/?type=corp` : 헤더 ☰·브랜드·언어만 · 드로어 안 CS홈/기업 B2B/유형 전환/캄프/패밀리 · 예시 보기
- PC 1440 · 모바일 390 · 가로 넘침 0px · 텍스트 잘림 0 · 콘솔/페이지 오류 0

BASE 미지정: 로컬(http.server + audit API 모의) 검증
BASE=https://cs.aidodo.kr: 라이브 검증
스크린샷: work/cs-aidodo/.qa/menu-side-20261218-{local|live}/
"""
import json, os, sys, threading, functools, http.server, socketserver, urllib.request, urllib.parse
os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright

CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
ROOT = "/workspace/work/cs-aidodo"
BASE = os.environ.get("BASE")
TAG = "live" if BASE else "local"
OUT = "/workspace/work/cs-aidodo/.qa/menu-side-20261218-" + TAG
os.makedirs(OUT, exist_ok=True)


def u(s, safe=""):
    return urllib.parse.quote(s, safe=safe)


CORP_Q = ("/sample/?name=%s&url=%s&type=corp&sector=%s&geo=%s&lang=ko"
          % (u("베스트에프에이(주)"), u("http://www.bestfa.co.kr"), u("제조·정밀가공"), u("창원")))
PUB_Q = ("/sample/?name=%s&url=%s&type=public&sector=%s&geo=%s&lang=ko"
         % (u("전주시청"), u("https://www.jeonju.go.kr"), u("공공·지방자치"), u("전북_전주")))
STORE_Q = ("/sample/?name=%s&url=%s&type=store&sector=%s&geo=%s&lang=ko"
           % (u("서울식당"), u("https://www.bestfa.co.kr"), u("한식"), u("강남구")))

report = {"tag": TAG, "ok": True, "checks": []}


def check(name, cond, detail=""):
    report["checks"].append({"name": name, "pass": bool(cond), "detail": str(detail)[:600]})
    if not cond:
        report["ok"] = False
        print("FAIL", name, str(detail)[:300])
    else:
        print("ok  ", name)


CLIP_JS = """(sel) => {
  const root = document.querySelector(sel);
  if (!root) return {missing: true};
  const bad = [];
  root.querySelectorAll('a,span,b,i,p,button,label,select').forEach(n => {
    const st = getComputedStyle(n);
    if (st.display === 'none' || st.visibility === 'hidden') return;
    if (n.children.length > 0) return;
    const txt = (n.textContent || '').trim();
    if (!txt) return;
    if (n.scrollWidth > n.clientWidth + 1) bad.push({cls: n.className, sw: n.scrollWidth, cw: n.clientWidth, txt: txt.slice(0, 40)});
  });
  return {bad: bad.slice(0, 8), sw: root.scrollWidth, cw: root.clientWidth};
}"""

HEADER_JS = """() => {
  const hdr = document.querySelector('header.top');
  const ti = hdr.querySelector('.top-inner');
  const kids = [...ti.children].filter(n => { const s = getComputedStyle(n); return s.display !== 'none' && s.visibility !== 'hidden'; });
  const tops = kids.map(n => Math.round(n.getBoundingClientRect().top));
  const h = Math.round(hdr.getBoundingClientRect().height);
  const buttons = [...hdr.querySelectorAll('button')].filter(b => { const r = b.getBoundingClientRect(); const s = getComputedStyle(b); return r.width > 0 && r.height > 0 && s.visibility !== 'hidden'; });
  return {
    h, kids: kids.length, tops,
    oneRow: tops.length > 0 && (Math.max(...tops) - Math.min(...tops)) <= 20,
    buttons: buttons.length,
    hasTabs: !!hdr.querySelector('nav.tabs, .tabs'),
    hasOrg: !!hdr.querySelector('#orgName'),
    over: Math.max(0, document.documentElement.scrollWidth - window.innerWidth),
    innerW: window.innerWidth
  };
}"""

RAIL_JS = """(id) => {
  const r = document.getElementById(id);
  if (!r) return {missing: true};
  const rect = r.getBoundingClientRect();
  const cs = getComputedStyle(r);
  const veil = document.querySelector('.rail-veil');
  const vr = veil ? veil.getBoundingClientRect() : null;
  const toggle = document.querySelector('[data-rail-open]');
  return {
    left: Math.round(rect.left), width: Math.round(rect.width), right: Math.round(rect.right),
    vis: cs.visibility, open: document.body.classList.contains('rail-open'),
    expanded: toggle ? toggle.getAttribute('aria-expanded') : null,
    veilShown: !!(veil && !veil.hidden && vr.width > 0),
    bodyOverflow: getComputedStyle(document.body).overflow
  };
}"""

MOCK_CORP = {
    "ok": True, "at": "2026-12-18T15:00:00Z", "name": "베스트에프에이(주)",
    "resolution": None, "directory_matches": [], "kamf_readiness": {"available": False},
    "site": {"checked": True, "url": "https://www.bestfa.co.kr/", "reachable": True, "http_status": 200},
    "score": {"value": 62, "grade": "C", "available": True, "breakdown": [
        {"key": k, "points": 4 if i % 3 else 3, "max": 5, "status": "pass" if i % 3 else "partial"}
        for i, k in enumerate(["robots", "crawler", "sitemap", "llms", "jsonld", "jsonld_entity", "faq", "jsonld_faq",
                               "meta", "og", "title", "description", "h1", "canonical", "body", "contact"])]},
}
MOCK_STORE = {
    "ok": True, "at": "2026-12-18T15:00:00Z", "name": "서울식당",
    "resolution": {"matched": True, "kind": "store", "name": "서울식당", "area": "서울특별시 강남구",
                   "address": "서울특별시 강남구 광평로47길 17"},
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
    req = urllib.request.Request(url, headers={"user-agent": "Mozilla/5.0 (cs-side-menu-verify)"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.status, r.read().decode("utf-8", "replace")


httpd, local_base = serve() if not BASE else (None, None)
base = (BASE or local_base).rstrip("/")

# ── 1) HTTP 200 + 마크업 반영 ──────────────────────────────────────────
st, main_body = fetch(base + "/")
check("main: HTTP 200", st == 200, st)
check("main: ☰ 드로어·뷰 링크 유지", all(x in main_body for x in ['id="csRail"', 'data-rail-open', 'data-rail-view="corp"', 'id="view-corp"', 'id="view-consult"']), "rail markup")
check("main: 상단 nav.tabs 제거", '<nav class="tabs"' not in main_body, "nav.tabs")
check("main: 기업 B2B·5개국어 로직 유지", all(x in main_body for x in ["CORP_MAIN", 'id="langSelect"', 'id="siteSelect"', 'id="cmSampleLink"']), "CORP_MAIN")

st, sample_body = fetch(base + CORP_Q)
check("sample: HTTP 200", st == 200, st)
check("sample: ☰ 드로어 신설", all(x in sample_body for x in ['id="sampleRail"', 'data-rail-open', 'class="rail-veil"', 'data-rail-close']), "sample rail")
check("sample: 드로어 안 CS홈·기업 B2B·캄프·유형 전환·패밀리 링크",
      all(x in sample_body for x in ['https://cs.aidodo.kr/', 'https://cs.aidodo.kr/#view-corp', 'https://kamf.aidodo.kr/?mode=owner',
                                     'data-sample-type="store"', 'data-sample-type="corp"', 'data-sample-type="public"',
                                     'https://b2b.aidodo.kr/', 'https://kamf.aidodo.kr/', 'https://geo.aidodo.kr/', 'https://aidodo.kr/']), "drawer links")
check("sample: 상단 preset-bar 제거 → 드로어 안 presetBar", '<div class="preset-bar"' not in sample_body and 'id="presetBar"' in sample_body, "presetBar")
check("sample: 하단 로그인 CTA 유지", "kamf.aidodo.kr에 로그인해 동의하시면 바로 정상 가동됩니다" in sample_body and 'id="applyBtn"' in sample_body, "CTA")

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])

    def new_ctx(w, h):
        ctx = b.new_context(viewport={"width": w, "height": h})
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
            ctx.route("**/v1/cs/**", lambda r: r.fulfill(status=200, content_type="application/json",
                                                          headers={"access-control-allow-origin": "*"}, body='{"ok":true}'))
        return ctx

    def hook_errors(pg, errs, label):
        pg.on("console", lambda m: errs.append("%s console.%s: %s" % (label, m.type, m.text[:200])) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errs.append("%s pageerror: %s" % (label, str(e)[:200])))

    # ════════════════════════════════════════════════════════════════
    # 2) MAIN — PC 1440
    # ════════════════════════════════════════════════════════════════
    ctx = new_ctx(1440, 900)
    pg = ctx.new_page()
    errs = []
    hook_errors(pg, errs, "main1440")
    pg.goto(base + "/", wait_until="load")
    pg.wait_for_timeout(1500 if BASE else 700)

    hd = pg.evaluate(HEADER_JS)
    check("main 1440: 헤더 단일 바(≤66px) · 탭 없음 · 넘침 0", hd["h"] <= 66 and hd["oneRow"] and hd["hasTabs"] is False and hd["over"] == 0 and hd["buttons"] == 1, hd)
    pg.screenshot(path="%s/main-1440-closed.png" % OUT)

    r0 = pg.evaluate(RAIL_JS, "csRail")
    check("main 1440: 드로어 기본 접힘", r0["left"] < 0 and r0["vis"] == "hidden" and r0["open"] is False and r0["expanded"] == "false" and r0["veilShown"] is False, r0)

    pg.click("[data-rail-open]"); pg.wait_for_timeout(320)
    r1 = pg.evaluate(RAIL_JS, "csRail")
    check("main 1440: ☰ 클릭 → 300px 드로어 열림 · 베일", r1["left"] == 0 and r1["width"] == 300 and r1["open"] and r1["expanded"] == "true" and r1["veilShown"], r1)
    pg.screenshot(path="%s/main-1440-open.png" % OUT)

    pg.click(".cs-rail [data-rail-close]"); pg.wait_for_timeout(320)
    r2 = pg.evaluate(RAIL_JS, "csRail")
    check("main 1440: ✕ 클릭 → 드로어 닫힘", r2["left"] < 0 and r2["open"] is False and r2["vis"] == "hidden" and r2["expanded"] == "false" and r2["veilShown"] is False, r2)

    pg.click("[data-rail-open]"); pg.wait_for_timeout(320)
    pg.keyboard.press("Escape"); pg.wait_for_timeout(320)
    r3 = pg.evaluate(RAIL_JS, "csRail")
    check("main 1440: ESC → 드로어 닫힘", r3["open"] is False and r3["left"] < 0, r3)

    pg.click("[data-rail-open]"); pg.wait_for_timeout(320)
    pg.mouse.click(1000, 450); pg.wait_for_timeout(320)
    r4 = pg.evaluate(RAIL_JS, "csRail")
    check("main 1440: 베일 클릭 → 드로어 닫힘", r4["open"] is False and r4["left"] < 0, r4)

    # 드로어 → 기업 B2B 화면 전환
    pg.click("[data-rail-open]"); pg.wait_for_timeout(300)
    pg.click('.cs-rail [data-rail-view="corp"]'); pg.wait_for_timeout(600)
    v = pg.evaluate("() => ({active: document.querySelector('.view.active').id, open: document.body.classList.contains('rail-open'), hash: location.hash, current: (document.querySelector('.cs-rail .rail-a[aria-current=\"true\"]')||{}).getAttribute ? document.querySelector('.cs-rail .rail-a[aria-current=\"true\"]').getAttribute('data-rail-view') : '', over: document.documentElement.scrollWidth-innerWidth})")
    check("main 1440: 드로어 '기업 B2B CS' → view-corp 전환 · 닫힘 · 넘침 0", v["active"] == "view-corp" and v["open"] is False and v["current"] == "corp" and v["over"] == 0, v)
    pg.screenshot(path="%s/main-1440-corp.png" % OUT)

    pg.click("[data-rail-open]"); pg.wait_for_timeout(300)
    pg.click('.cs-rail [data-rail-view="consult"]'); pg.wait_for_timeout(400)
    v2 = pg.evaluate("() => ({active: document.querySelector('.view.active').id, hash: location.hash})")
    check("main 1440: 드로어 '상담' → view-consult 복귀", v2["active"] == "view-consult", v2)

    # FAQ 앵커 이동
    pg.click("[data-rail-open]"); pg.wait_for_timeout(300)
    pg.click('.cs-rail [data-rail-anchor="faq"]'); pg.wait_for_timeout(900)
    fa = pg.evaluate("() => ({open: document.body.classList.contains('rail-open'), y: window.scrollY, faqTop: Math.round(document.getElementById('faq').getBoundingClientRect().top)})")
    check("main 1440: 드로어 FAQ 앵커 → 닫힘 + FAQ 위치로 이동", fa["open"] is False and fa["y"] > 50 and fa["faqTop"] < 400, fa)

    # 프로젝트 선택(드로어 안 siteSelect)
    pg.evaluate("() => window.scrollTo(0,0)")
    pg.click("[data-rail-open]"); pg.wait_for_timeout(300)
    pg.select_option("#siteSelect", "kamf"); pg.wait_for_timeout(400)
    ss = pg.evaluate("() => ({val: document.getElementById('siteSelect').value, open: document.body.classList.contains('rail-open')})")
    check("main 1440: 드로어 접속 프로젝트 선택 → 값 반영 · 닫힘", ss["val"] == "kamf" and ss["open"] is False, ss)

    # 하단 CTA → 상담 접수 모달
    pg.click("[data-rail-open]"); pg.wait_for_timeout(300)
    pg.click(".cs-rail [data-rail-intake]"); pg.wait_for_timeout(500)
    cta = pg.evaluate("() => ({open: document.body.classList.contains('rail-open'), modal: document.getElementById('intakeModal').classList.contains('open'), active: document.querySelector('.view.active').id})")
    check("main 1440: 드로어 CTA → 상담 접수 모달 · 드로어 닫힘", cta["open"] is False and cta["modal"] is True and cta["active"] == "view-consult", cta)
    pg.keyboard.press("Escape"); pg.wait_for_timeout(200)

    # 해시 직접 진입 유지 (#view-corp, #view-trace)
    pg.goto(base + "/#view-corp", wait_until="load"); pg.wait_for_timeout(1200 if BASE else 600)
    hv = pg.evaluate("() => ({active: document.querySelector('.view.active').id, current: document.querySelector('.cs-rail .rail-a[aria-current=\"true\"]').getAttribute('data-rail-view'), open: document.body.classList.contains('rail-open')})")
    check("main 1440: #view-corp 해시 직접 진입 유지", hv["active"] == "view-corp" and hv["current"] == "corp" and hv["open"] is False, hv)
    pg.goto(base + "/#view-trace", wait_until="load"); pg.wait_for_timeout(1200 if BASE else 600)
    hv2 = pg.evaluate("() => ({active: document.querySelector('.view.active').id, over: document.documentElement.scrollWidth-innerWidth})")
    check("main 1440: #view-trace 해시 직접 진입 유지", hv2["active"] == "view-trace" and hv2["over"] == 0, hv2)
    check("main 1440: 콘솔·페이지 오류 0", not errs, errs[:3])
    ctx.close()

    # ════════════════════════════════════════════════════════════════
    # 3) MAIN — 모바일 390 · 5개국어
    # ════════════════════════════════════════════════════════════════
    ctx = new_ctx(390, 844)
    pg = ctx.new_page()
    errs_m = []
    hook_errors(pg, errs_m, "main390")
    pg.goto(base + "/", wait_until="load")
    pg.wait_for_timeout(1500 if BASE else 700)
    hm = pg.evaluate(HEADER_JS)
    check("main 390: 상단 바 1줄(≤62px) · 넘침 0 · 버튼 ☰만", hm["h"] <= 62 and hm["oneRow"] and hm["over"] == 0 and hm["buttons"] == 1 and hm["hasTabs"] is False, hm)
    pg.screenshot(path="%s/main-390-closed.png" % OUT)

    pg.click("[data-rail-open]"); pg.wait_for_timeout(320)
    r390 = pg.evaluate(RAIL_JS, "csRail")
    check("main 390: ☰ → 드로어 300px · 화면 안 · 베일", r390["left"] == 0 and r390["width"] == 300 and r390["right"] <= 390 and r390["veilShown"], r390)
    cl = pg.evaluate(CLIP_JS, "#csRail")
    check("main 390: 드로어 텍스트 잘림 0 · 넘침 0", not cl.get("missing") and not cl["bad"] and cl["sw"] <= cl["cw"] + 1, cl)
    pg.screenshot(path="%s/main-390-open.png" % OUT)
    pg.mouse.click(360, 500); pg.wait_for_timeout(300)
    check("main 390: 베일 탭 → 닫힘", pg.evaluate(RAIL_JS, "csRail")["open"] is False, "")

    LANG_EXPECT = {"ko": "상담 · 첫 화면", "en": "Consult · Start", "ja": "相談・最初の画面", "vi": "Tư vấn · Màn hình đầu", "zh": "咨询 · 首页"}
    for lang in ["ko", "en", "ja", "vi", "zh"]:
        pg.select_option("#langSelect", lang); pg.wait_for_timeout(350)
        pg.click("[data-rail-open]"); pg.wait_for_timeout(320)
        d = pg.evaluate("""() => ({
          lang: document.documentElement.lang,
          label: document.querySelector('.cs-rail .rail-a[data-rail-view=\"consult\"] span').textContent,
          info: (document.querySelector('.cs-rail .rail-info p')||{}).textContent || '',
          selectLabel: (document.querySelector('.cs-rail label.rail-h')||{}).textContent || '',
          over: document.documentElement.scrollWidth - window.innerWidth
        })""")
        cl = pg.evaluate(CLIP_JS, "#csRail")
        ok = (d["lang"] == lang and d["label"].strip() == LANG_EXPECT[lang] and d["over"] == 0 and not cl["bad"] and cl["sw"] <= cl["cw"] + 1)
        check("main 390 lang %s: 드로어 번역·넘침 0·잘림 0" % lang, ok, (d, cl.get("bad")))
        pg.screenshot(path="%s/main-390-open-%s.png" % (OUT, lang))
        pg.click(".cs-rail [data-rail-close]"); pg.wait_for_timeout(280)
    check("main 390: 콘솔·페이지 오류 0", not errs_m, errs_m[:3])
    ctx.close()

    # ════════════════════════════════════════════════════════════════
    # 4) SAMPLE — PC 1440
    # ════════════════════════════════════════════════════════════════
    ctx = new_ctx(1440, 900)
    pg = ctx.new_page()
    errs_s = []
    hook_errors(pg, errs_s, "sample1440")
    pg.goto(base + CORP_Q, wait_until="load")
    pg.wait_for_timeout(2600 if BASE else 900)
    if BASE:
        try:
            pg.wait_for_function("() => { var g=document.getElementById('geoSrc'); return g && !g.classList.contains('wait'); }", timeout=20000)
        except Exception:
            pass

    hs = pg.evaluate(HEADER_JS)
    check("sample 1440: 헤더 = ☰·브랜드·언어만(≤64px) · #orgName은 본문으로 이동", hs["h"] <= 64 and hs["oneRow"] and hs["buttons"] == 1 and hs["hasOrg"] is False and hs["over"] == 0, hs)
    org = pg.evaluate("() => ({inMain: !!document.querySelector('main .org #orgName'), name: document.getElementById('orgName').textContent, headerHasOrg: !!document.querySelector('header.top .org')})")
    check("sample 1440: 기관 제목·메타는 main 상단 유지", org["inMain"] and org["name"] == "베스트에프에이(주)" and org["headerHasOrg"] is False, org)
    pg.screenshot(path="%s/sample-1440-closed.png" % OUT)

    r0 = pg.evaluate(RAIL_JS, "sampleRail")
    check("sample 1440: 드로어 기본 접힘", r0["left"] < 0 and r0["width"] == 300 and r0["open"] is False and r0["vis"] == "hidden" and r0["expanded"] == "false" and r0["veilShown"] is False, r0)

    pg.click("[data-rail-open]"); pg.wait_for_timeout(320)
    r1 = pg.evaluate(RAIL_JS, "sampleRail")
    check("sample 1440: ☰ 클릭 → 300px 드로어 열림 · 베일", r1["left"] == 0 and r1["width"] == 300 and r1["open"] and r1["expanded"] == "true" and r1["veilShown"], r1)
    dl = pg.evaluate("""() => {
      const rail = document.getElementById('sampleRail');
      const byHref = h => !!rail.querySelector('a[href="'+h+'"]');
      const tl = [...rail.querySelectorAll('[data-sample-type]')].map(a => ({t: a.getAttribute('data-sample-type'), cur: a.getAttribute('aria-current'), href: a.getAttribute('href')}));
      return {
        csHome: byHref('https://cs.aidodo.kr/'),
        corp: byHref('https://cs.aidodo.kr/#view-corp'),
        kamf: byHref('https://kamf.aidodo.kr/?mode=owner'),
        family: rail.querySelectorAll('.rail-plat-l a').length,
        types: tl,
        presetHidden: document.getElementById('presetWrap').hidden
      };
    }""")
    check("sample 1440: 드로어 구성(CS홈·기업 B2B·캄프·패밀리 · 유형 3개 · 현재 corp)",
          dl["csHome"] and dl["corp"] and dl["kamf"] and dl["family"] >= 9 and len(dl["types"]) == 3
          and [x["t"] for x in dl["types"]] == ["store", "corp", "public"]
          and [x["cur"] for x in dl["types"]] == [None, "page", None], dl)
    check("sample 1440: name 파라미터 샘플은 예시 보기 숨김", dl["presetHidden"] is True, dl["presetHidden"])
    cl = pg.evaluate(CLIP_JS, "#sampleRail")
    check("sample 1440: 드로어 텍스트 잘림 0 · 넘침 0", not cl.get("missing") and not cl["bad"] and cl["sw"] <= cl["cw"] + 1, cl)
    pg.screenshot(path="%s/sample-1440-open.png" % OUT)

    pg.click(".cs-rail [data-rail-close]"); pg.wait_for_timeout(320)
    check("sample 1440: ✕ 클릭 → 드로어 닫힘", pg.evaluate(RAIL_JS, "sampleRail")["open"] is False, "")

    pg.click("[data-rail-open]"); pg.wait_for_timeout(320)
    pg.keyboard.press("Escape"); pg.wait_for_timeout(320)
    check("sample 1440: ESC → 드로어 닫힘", pg.evaluate(RAIL_JS, "sampleRail")["open"] is False, "")

    pg.click("[data-rail-open]"); pg.wait_for_timeout(320)
    pg.mouse.click(1000, 450); pg.wait_for_timeout(320)
    check("sample 1440: 베일 클릭 → 드로어 닫힘", pg.evaluate(RAIL_JS, "sampleRail")["open"] is False, "")

    # 유형 전환: corp → public → store → corp (드로어 링크 네비게이션)
    pg.click("[data-rail-open]"); pg.wait_for_timeout(300)
    with pg.expect_navigation(wait_until="load"):
        pg.click('#sampleRail [data-sample-type="public"]')
    pg.wait_for_timeout(2200 if BASE else 800)
    tp = pg.evaluate("""() => ({
      kind: document.getElementById('kindChip').textContent,
      deepHidden: document.getElementById('corpDeep').hidden,
      cur: (document.querySelector('#sampleRail [data-sample-type][aria-current="page"]')||{}).getAttribute ? document.querySelector('#sampleRail [data-sample-type][aria-current="page"]').getAttribute('data-sample-type') : '',
      name: document.getElementById('orgName').textContent,
      over: document.documentElement.scrollWidth - window.innerWidth,
      open: document.body.classList.contains('rail-open')
    })""")
    check("sample 1440: 드로어 '공공기관' → public 샘플 전환(기업 섹션 숨김) · 넘침 0", tp["kind"] == "공공기관" and tp["deepHidden"] is True and tp["cur"] == "public" and tp["name"] == "베스트에프에이(주)" and tp["over"] == 0 and tp["open"] is False, tp)
    pg.screenshot(path="%s/sample-1440-public.png" % OUT)

    pg.click("[data-rail-open]"); pg.wait_for_timeout(300)
    with pg.expect_navigation(wait_until="load"):
        pg.click('#sampleRail [data-sample-type="store"]')
    pg.wait_for_timeout(2200 if BASE else 800)
    ts = pg.evaluate("""() => ({
      kind: document.getElementById('kindChip').textContent,
      deepHidden: document.getElementById('corpDeep').hidden,
      cur: (document.querySelector('#sampleRail [data-sample-type][aria-current="page"]')||{}).getAttribute ? document.querySelector('#sampleRail [data-sample-type][aria-current="page"]').getAttribute('data-sample-type') : '',
      hasUrl: location.search.indexOf('url=') >= 0,
      over: document.documentElement.scrollWidth - window.innerWidth
    })""")
    check("sample 1440: 드로어 '매장' → store 샘플 전환 · URL 유지 · 넘침 0", ts["kind"] == "소상공인 매장" and ts["deepHidden"] is True and ts["cur"] == "store" and ts["hasUrl"] and ts["over"] == 0, ts)

    pg.click("[data-rail-open]"); pg.wait_for_timeout(300)
    with pg.expect_navigation(wait_until="load"):
        pg.click('#sampleRail [data-sample-type="corp"]')
    pg.wait_for_timeout(2200 if BASE else 800)
    tc = pg.evaluate("""() => ({
      kind: document.getElementById('kindChip').textContent,
      deepHidden: document.getElementById('corpDeep').hidden,
      cur: (document.querySelector('#sampleRail [data-sample-type][aria-current="page"]')||{}).getAttribute ? document.querySelector('#sampleRail [data-sample-type][aria-current=\"page\"]').getAttribute('data-sample-type') : '',
      over: document.documentElement.scrollWidth - window.innerWidth
    })""")
    check("sample 1440: 드로어 '기업 B2B' → corp 복귀(기업 전용 섹션 표시)", tc["kind"] == "기업" and tc["deepHidden"] is False and tc["cur"] == "corp" and tc["over"] == 0, tc)
    pg.screenshot(path="%s/sample-1440-corp-return.png" % OUT)

    # 예시 보기(파라미터 없는 진입) — 드로어 안에서 노출·전환
    pg.goto(base + "/sample/?type=corp", wait_until="load")
    pg.wait_for_timeout(2200 if BASE else 800)
    pg.click("[data-rail-open]"); pg.wait_for_timeout(320)
    pv = pg.evaluate("""() => ({
      wrapHidden: document.getElementById('presetWrap').hidden,
      barHidden: document.getElementById('presetBar').hidden,
      n: document.querySelectorAll('#presetBar [data-preset]').length,
      topHasPreset: !!document.querySelector('header.top #presetBar, main #presetBar')
    })""")
    check("sample no-param: 드로어 안 '예시 보기' 5개 노출(상단 아님)", pv["wrapHidden"] is False and pv["barHidden"] is False and pv["n"] == 5 and pv["topHasPreset"] is False, pv)
    pg.screenshot(path="%s/sample-1440-presets-open.png" % OUT)
    pg.click('#presetBar [data-preset="2"]'); pg.wait_for_timeout(900)
    pr = pg.evaluate("() => ({name: document.getElementById('orgName').textContent, kind: document.getElementById('kindChip').textContent, pressed: document.querySelector('#presetBar [aria-pressed=\"true\"]') ? document.querySelector('#presetBar [aria-pressed=\"true\"]').textContent : ''})")
    check("sample 1440: 드로어 예시 '전주시청' → 샘플 전환", pr["name"] == "전주시청" and pr["kind"] == "공공기관" and pr["pressed"] == "전주시청", pr)
    check("sample 1440: 콘솔·페이지 오류 0", not errs_s, errs_s[:3])
    ctx.close()

    # ════════════════════════════════════════════════════════════════
    # 5) SAMPLE — 모바일 390 · 5개국어
    # ════════════════════════════════════════════════════════════════
    ctx = new_ctx(390, 844)
    pg = ctx.new_page()
    errs_sm = []
    hook_errors(pg, errs_sm, "sample390")
    pg.goto(base + CORP_Q, wait_until="load")
    pg.wait_for_timeout(2400 if BASE else 800)
    hm = pg.evaluate(HEADER_JS)
    check("sample 390: 상단 바 1줄(≤62px) · ☰·브랜드·언어만 · 넘침 0", hm["h"] <= 62 and hm["oneRow"] and hm["buttons"] == 1 and hm["hasTabs"] is False and hm["over"] == 0 and hm["hasOrg"] is False, hm)
    pg.screenshot(path="%s/sample-390-closed.png" % OUT)

    pg.click("[data-rail-open]"); pg.wait_for_timeout(320)
    r390 = pg.evaluate(RAIL_JS, "sampleRail")
    check("sample 390: ☰ → 드로어 300px · 화면 안 · 베일", r390["left"] == 0 and r390["width"] == 300 and r390["right"] <= 390 and r390["veilShown"], r390)
    cl = pg.evaluate(CLIP_JS, "#sampleRail")
    check("sample 390: 드로어 텍스트 잘림 0 · 넘침 0", not cl.get("missing") and not cl["bad"] and cl["sw"] <= cl["cw"] + 1, cl)
    pg.screenshot(path="%s/sample-390-open.png" % OUT)
    pg.mouse.click(360, 500); pg.wait_for_timeout(300)
    check("sample 390: 베일 탭 → 닫힘", pg.evaluate(RAIL_JS, "sampleRail")["open"] is False, "")

    LANG_HOME = {"ko": "CS 메인 홈", "en": "CS home", "ja": "CS ホーム", "vi": "Trang CS chính", "zh": "CS 首页"}
    LANG_TYPE = {"ko": "샘플 유형 전환", "en": "Sample type", "ja": "サンプル種別", "vi": "Loại mẫu", "zh": "示例类型切换"}
    for lang in ["ko", "en", "ja", "vi", "zh"]:
        pg.select_option("#langSelect", lang); pg.wait_for_timeout(400)
        pg.click("[data-rail-open]"); pg.wait_for_timeout(320)
        d = pg.evaluate("""() => ({
          lang: document.documentElement.lang,
          home: document.querySelector('#sampleRail [data-k="railCsHome"]').textContent,
          typeH: document.querySelector('#sampleRail [data-k="railhType"]').textContent,
          publicHref: (document.querySelector('#sampleRail [data-sample-type="public"]')||{}).getAttribute('href') || '',
          over: document.documentElement.scrollWidth - window.innerWidth
        })""")
        cl = pg.evaluate(CLIP_JS, "#sampleRail")
        ok = (d["lang"] == lang and d["home"].strip() == LANG_HOME[lang] and d["typeH"].strip() == LANG_TYPE[lang]
              and ("lang=" + lang) in d["publicHref"] and d["over"] == 0 and not cl["bad"] and cl["sw"] <= cl["cw"] + 1)
        check("sample 390 lang %s: 드로어 번역·유형 링크 언어 유지·넘침 0·잘림 0" % lang, ok, (d, cl.get("bad")))
        pg.screenshot(path="%s/sample-390-open-%s.png" % (OUT, lang))
        pg.click(".cs-rail [data-rail-close]"); pg.wait_for_timeout(280)

    check("sample 390: 콘솔·페이지 오류 0", not errs_sm, errs_sm[:3])
    ctx.close()

    # main 1440 errs
    b.close()

json.dump(report, open("%s/report.json" % OUT, "w"), ensure_ascii=False, indent=1)
passed = sum(1 for c in report["checks"] if c["pass"])
print("\n%s %d/%d  (%s)" % ("OK" if report["ok"] else "FAILED", passed, len(report["checks"]), OUT))
sys.exit(0 if report["ok"] else 1)
