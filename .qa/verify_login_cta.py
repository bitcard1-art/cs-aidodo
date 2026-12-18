#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cs.aidodo.kr/sample/ 하단 '로그인·동의' CTA + 요금 표기 검증.

- BASE 미지정: 로컬(http.server + audit API 모의)에서 5개국어·모바일·기업/매장/공공 확인
- BASE=https://cs.aidodo.kr: 라이브 HTTP 200·본문 반영·브라우저 렌더 확인
스크린샷: work/cs-aidodo/.qa/login-cta-20261218-{local|live}/
"""
import json, os, sys, threading, functools, http.server, socketserver, urllib.request
os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright

CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
ROOT = "/workspace/work/cs-aidodo"
BASE = os.environ.get("BASE")  # 예: https://cs.aidodo.kr
TAG = "live" if BASE else "local"
OUT = "/workspace/work/cs-aidodo/.qa/login-cta-20261218-" + TAG
os.makedirs(OUT, exist_ok=True)

STORE_Q = ("/sample/?name=%EC%84%9C%EC%9A%B8%EC%8B%9D%EB%8B%B9&type=store"
           "&sector=%ED%95%9C%EC%8B%9D&geo=%EA%B0%95%EB%82%A8%EA%B5%AC&lang=ko")
CORP_Q = ("/sample/?name=%EB%B2%A0%EC%8A%A4%ED%8A%B8%EC%97%90%ED%94%84%EC%97%90%EC%9D%B4%28%EC%A3%BC%29"
          "&url=http://www.bestfa.co.kr&type=corp&sector=%EC%A0%9C%EC%A1%B0%C2%B7%EC%A0%95%EB%B0%80%EA%B0%80%EA%B3%B5"
          "&geo=%EC%B0%BD%EC%9B%90&lang=ko")
PUB_Q = ("/sample/?name=%EC%A0%84%EC%A3%BC%EC%8B%9C%EC%B2%AD&url=https://www.jeonju.go.kr"
         "&type=public&sector=%EA%B3%B5%EA%B3%B5%C2%B7%EC%A7%80%EB%B0%A9%EC%9E%90%EC%B9%98"
         "&geo=%EC%A0%84%EB%B6%81_%EC%A0%84%EC%A3%BC&lang=ko")

CTA_HREF = "https://kamf.aidodo.kr/?mode=owner"
KO_T = "kamf.aidodo.kr에 로그인해 동의하시면 바로 정상 가동됩니다"
KO_BTN = "kamf.aidodo.kr 로그인·동의하기"

report = {"tag": TAG, "ok": True, "checks": []}


def check(name, cond, detail=""):
    report["checks"].append({"name": name, "pass": bool(cond), "detail": str(detail)[:500]})
    if not cond:
        report["ok"] = False
        print("FAIL", name, str(detail)[:300])
    else:
        print("ok  ", name)


MEASURE = """() => {
  const de = document.documentElement;
  const over = Math.max(0, de.scrollWidth - window.innerWidth);
  const clipped = [];
  document.querySelectorAll('.cta, .cta h2, .cta p, .cta .cta-next, .btn-cta, .bcard, .bcard .bq, .bcard .c, .demo-bar-in, .p-head h2').forEach(n => {
    if (n.scrollWidth > n.clientWidth + 1) clipped.push({cls: n.className, sw: n.scrollWidth, cw: n.clientWidth, txt: (n.textContent || '').trim().slice(0, 50)});
  });
  const a = document.getElementById('applyBtn');
  const r = a ? a.getBoundingClientRect() : null;
  const cta = document.querySelector('.cta');
  const cr = cta ? cta.getBoundingClientRect() : null;
  return {
    lang: de.lang,
    ctaH: (document.getElementById('ctaH') || {}).textContent || '',
    ctaLead: (document.getElementById('ctaLead') || {}).textContent || '',
    ctaNext: (document.getElementById('ctaNext') || {}).textContent || '',
    ctaBtn: (document.querySelector('[data-k="ctaBtn"]') || {}).textContent || '',
    ctaNote: document.querySelector('[data-k="ctaNote"]') ? document.querySelector('[data-k="ctaNote"]').textContent : '',
    applyTag: a ? a.tagName : '',
    applyHref: a ? a.getAttribute('href') : '',
    applyTarget: a ? a.getAttribute('target') : '',
    applyRel: a ? (a.getAttribute('rel') || '') : '',
    applyW: r ? Math.round(r.width) : 0, applyH: r ? Math.round(r.height) : 0,
    btnInCta: !!(r && cr && r.left >= cr.left - 1 && r.right <= cr.right + 1),
    benText: (document.getElementById('benefits') || {}).innerText || '',
    bodyText: document.body.innerText,
    over, clipped, innerW: window.innerWidth
  };
}"""

MOCK_STORE = {
    "ok": True, "at": "2026-12-18T15:00:00Z",
    "name": "서울식당",
    "resolution": {"matched": True, "kind": "store", "name": "서울식당", "area": "서울특별시 강남구",
                   "address": "서울특별시 강남구 광평로47길 17"},
    "directory_matches": [],
    "kamf_readiness": {
        "available": True, "value": 90, "grade": "A", "scenario": "ai_page_open",
        "ai_page": {"open": True, "status": "open"},
        "upgrade": {"available": False, "message": {"ko": "사장님 동의(개통) 완료 — KAMF 전용 AI 페이지가 열려 있습니다."}},
        "items": [
            {"key": "store_info", "status": "pass", "points": 15, "max": 15},
            {"key": "directory", "status": "pass", "points": 10, "max": 10},
            {"key": "consent", "status": "pass", "points": 15, "max": 15},
            {"key": "jsonld", "status": "pass", "points": 15, "max": 15},
            {"key": "ai_manager", "status": "pass", "points": 15, "max": 15},
            {"key": "multilingual_mcp", "status": "pass", "points": 10, "max": 10},
            {"key": "menu_service", "status": "pass", "points": 10, "max": 10},
            {"key": "website", "status": "fail", "points": 0, "max": 10},
        ],
    },
    "score": {"value": None, "available": False, "grade": None, "breakdown": []},
}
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


def serve():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT)
    handler.log_message = lambda *a, **k: None
    httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, "http://127.0.0.1:%d" % port


def fetch(url):
    req = urllib.request.Request(url, headers={"user-agent": "Mozilla/5.0 (cs-sample-verify)"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.status, r.read().decode("utf-8", "replace")


httpd, local_base = serve() if not BASE else (None, None)
base = (BASE or local_base).rstrip("/")

# ── 1) HTTP 200 + 본문 반영 (로컬은 http.server, 라이브는 실제 서버) ─────────
raw = {}
for label, q in [("store", STORE_Q), ("corp", CORP_Q), ("public", PUB_Q)]:
    status, body = fetch(base + q)
    raw[label] = body
    check("%s: HTTP 200" % label, status == 200, status)
    check("%s: 새 제목 반영" % label, KO_T in body, KO_T)
    check("%s: 새 버튼 링크 반영" % label, CTA_HREF in body and KO_BTN in body, "applyBtn anchor")
    check("%s: 구 문구 '사장님 승인 한 번이면' 제거" % label, "승인 한 번이면" not in body and "대표 승인 한 번이면" not in body)
    check("%s: '500원 체험' 제거" % label, ("500원 체험" not in body) and ("500 KRW" not in body) and ("500ウォン" not in body)
          and ("500 KRW" not in body) and ("500 韩元" not in body) and ("500 韓元" not in body))
    check("%s: 새 요금 문구" % label, "첫 3개월 무료 파일럿" in body and "29,000원부터(VAT 별도)" in body)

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
    pg = ctx.new_page()
    errs = []
    pg.on("console", lambda m: errs.append("console.%s: %s" % (m.type, m.text[:200])) if m.type == "error" else None)
    pg.on("pageerror", lambda e: errs.append("pageerror: %s" % str(e)[:200]))

    for label, q in [("store", STORE_Q), ("corp", CORP_Q), ("public", PUB_Q)]:
        pg.goto(base + q, wait_until="load")
        pg.wait_for_timeout(2600 if BASE else 900)
        d = pg.evaluate(MEASURE)
        report[label] = {k: d[k] for k in ("lang", "ctaH", "ctaLead", "ctaNext", "ctaBtn", "ctaNote",
                                            "applyTag", "applyHref", "applyTarget", "applyW", "applyH", "over", "clipped")}
        check("%s: 제목 = 새 문구" % label, d["ctaH"].strip() == KO_T, d["ctaH"])
        check("%s: 버튼 <a> + kamf 로그인 직결" % label,
              d["applyTag"] == "A" and d["applyHref"] == CTA_HREF and d["applyTarget"] == "_blank"
              and "noopener" in d["applyRel"], (d["applyTag"], d["applyHref"], d["applyTarget"], d["applyRel"]))
        check("%s: 버튼 문구" % label, d["ctaBtn"].strip() == KO_BTN, d["ctaBtn"])
        check("%s: 안내 문구에 담당자/신청 대기 없음" % label,
              "담당자" not in d["ctaLead"] and "신청" not in d["ctaLead"] and "kamf.aidodo.kr" in d["ctaLead"], d["ctaLead"])
        check("%s: 다음 행동 문구에 정상 가동·전용 매니저/CS" % label,
              "정상 가동" in d["ctaNext"] and "kamf.aidodo.kr" in d["ctaNext"], d["ctaNext"])
        _cta_txt = d["ctaH"] + d["ctaLead"] + d["ctaNext"] + d["ctaBtn"]
        check("%s: 하단 CTA에 승인 대기 표현 없음" % label, "승인" not in _cta_txt, "승인 count=%d" % _cta_txt.count("승인"))
        check("%s: 1440 가로 넘침 0" % label, d["over"] == 0, d["over"])
        check("%s: 1440 텍스트 잘림 0" % label, not d["clipped"], d["clipped"][:3])
        check("%s: 버튼 CTA 영역 안" % label, d["btnInCta"], (d["applyW"], d["applyH"]))
        pg.screenshot(path="%s/%s-1440-ko.png" % (OUT, label), full_page=True)
        pg.locator(".cta").scroll_into_view_if_needed()
        pg.screenshot(path="%s/%s-1440-ko-cta.png" % (OUT, label))

    # ── 2) 매장 5개국어 전환 ───────────────────────────────────────────
    pg.goto(base + STORE_Q, wait_until="load")
    pg.wait_for_timeout(2600 if BASE else 900)
    for lang in ["ko", "en", "ja", "vi", "zh"]:
        pg.select_option("#langSelect", lang)
        pg.wait_for_timeout(300)
        d = pg.evaluate(MEASURE)
        ok = (d["lang"] == lang and "kamf.aidodo.kr" in d["ctaH"] and "kamf.aidodo.kr" in d["ctaBtn"]
              and d["applyTag"] == "A" and d["applyHref"] == CTA_HREF
              and d["over"] == 0 and not d["clipped"])
        check("lang %s: CTA 번역·링크·레이아웃" % lang, ok, (d["ctaH"], d["ctaBtn"], d["over"], d["clipped"][:2]))
        if lang == "en":
            check("lang en: 요금 표기(3개월 무료·29,000·VAT)", "First 3 months free pilot" in d["benText"] and "29,000" in d["benText"] and "VAT" in d["benText"], d["benText"][-160:])
        if lang == "ko":
            check("lang ko: ④ 카드에 새 요금·구 500원 없음", "29,000원부터(VAT 별도)" in d["benText"] and "500원" not in d["benText"], d["benText"][-160:])
        if lang in ("ja", "vi", "zh"):
            check("lang %s: ④ 카드 29,000 표기·500 없음" % lang, "29,000" in d["benText"].replace(".", ",") and "500" not in d["benText"], d["benText"][-160:])
        if lang in ("ko", "en", "ja", "vi", "zh"):
            pg.locator(".cta").scroll_into_view_if_needed()
            pg.screenshot(path="%s/store-cta-1440-%s.png" % (OUT, lang))
    pg.select_option("#langSelect", "ko")
    pg.wait_for_timeout(200)

    # ── 3) 모바일 390 ─────────────────────────────────────────────────
    pg.set_viewport_size({"width": 390, "height": 844})
    pg.wait_for_timeout(400)
    d = pg.evaluate(MEASURE)
    check("390: 가로 넘침 0", d["over"] == 0, d["over"])
    check("390: 텍스트 잘림 0", not d["clipped"], d["clipped"][:3])
    check("390: 버튼 폭이 화면 안", d["applyW"] <= 390 and d["btnInCta"], (d["applyW"], d["btnInCta"]))
    pg.screenshot(path="%s/store-390-ko.png" % OUT, full_page=True)
    pg.locator(".cta").scroll_into_view_if_needed()
    pg.screenshot(path="%s/store-390-ko-cta.png" % OUT)

    # 기업 390
    pg.set_viewport_size({"width": 390, "height": 844})
    pg.goto(base + CORP_Q, wait_until="load")
    pg.wait_for_timeout(2400 if BASE else 700)
    d = pg.evaluate(MEASURE)
    check("corp 390: 가로 넘침 0·잘림 0", d["over"] == 0 and not d["clipped"], (d["over"], d["clipped"][:2]))
    pg.screenshot(path="%s/corp-390-ko.png" % OUT, full_page=True)

    check("콘솔·페이지 오류 0", len(errs) == 0, errs[:4])
    b.close()

json.dump(report, open("%s/report.json" % OUT, "w"), ensure_ascii=False, indent=1)
passed = sum(1 for c in report["checks"] if c["pass"])
print("\n%s %d/%d  (%s)" % ("OK" if report["ok"] else "FAILED", passed, len(report["checks"]), OUT))
sys.exit(0 if report["ok"] else 1)
