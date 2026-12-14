#!/usr/bin/env python3
"""③ '정식 연동 시 바로 얻는 4가지' 섹션 — 전달력·모바일 잘림 검증.

- 로컬(http.server) 또는 라이브(cs.aidodo.kr) 모두 지원: BASE 환경변수/인자로 지정
- 1440·390·360·320 폭에서 가로 넘침 0, 텍스트 잘림 0, 콘솔 오류 0
- 5개국어(ko/en/ja/vi/zh) 카드 4장 + 제목/부제 번역 반영
- 공공(type=public) 카드에 매출 문구가 남지 않는지
스크린샷: work/_csfix/{tag}/
"""
import json, os, sys, threading, functools, http.server, socketserver
os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright

CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
ROOT = "/workspace/work/cs-aidodo"
TAG = sys.argv[1] if len(sys.argv) > 1 else "local"
BASE = os.environ.get("BASE")  # 예: https://cs.aidodo.kr
OUT = "/workspace/work/_csfix/" + TAG
os.makedirs(OUT, exist_ok=True)

Q = ("/sample/?name=%28%EC%A3%BC%29%EC%97%90%EC%8A%A4%EC%9D%B4%EC%BD%94%EB%A6%AC%EC%95%84"
     "&url=https%3A%2F%2Fsekorea.co.kr&type=company"
     "&sector=IT%C2%B7%EB%B3%B4%EC%95%88%C2%B7%ED%81%B4%EB%9D%BC%EC%9A%B0%EB%93%9C&geo=%EB%8C%80%EA%B5%AC_%EC%88%98%EC%84%B1%EA%B5%AC")
PUB_Q = ("/sample/?name=%EC%A0%84%EC%A3%BC%EC%8B%9C%EC%B2%AD&url=https%3A%2F%2Fwww.jeonju.go.kr"
         "&type=public&sector=%EA%B3%B5%EA%B3%B5%C2%B7%EC%A7%80%EB%B0%A9%EC%9E%90%EC%B9%98&geo=%EC%A0%84%EB%B6%81_%EC%A0%84%EC%A3%BC&lang=ko")

report = {"tag": TAG, "ok": True, "checks": []}
def check(name, cond, detail=""):
    report["checks"].append({"name": name, "pass": bool(cond), "detail": str(detail)[:400]})
    if not cond:
        report["ok"] = False
        print("FAIL", name, detail)
    else:
        print("ok  ", name)

MEASURE = """() => {
  const de = document.documentElement;
  const over = Math.max(0, de.scrollWidth - window.innerWidth);
  const clipped = [];
  document.querySelectorAll('.p-head, .p-head h2, .p-head .aside, .bcard, .bcard h3, .bcard p, .bcard .bkick, .bcard .bq, .bcard .c, .sec-note, .cta, .cta .cta-next, .cta h2, .cta p, .btn-cta, .demo-bar-in, .org .meta, .chat-log, .input-row').forEach(n => {
    if (n.scrollWidth > n.clientWidth + 1) clipped.push({sel: n.className || n.tagName, sw: n.scrollWidth, cw: n.clientWidth, txt: (n.textContent||'').trim().slice(0,40)});
  });
  const cards = [...document.querySelectorAll('#benefits .bcard')].map(c => {
    const r = c.getBoundingClientRect();
    return {t: c.querySelector('h3').textContent, right: Math.round(r.right), w: Math.round(r.width),
            clipped: c.scrollWidth > c.clientWidth + 1};
  });
  const head = document.querySelector('.sec-ben .p-head');
  const as = document.querySelector('.sec-ben .p-head .aside');
  return {innerW: window.innerWidth, scrollW: de.scrollWidth, over, clipped, cards,
    cardsOutside: cards.filter(c => c.right > window.innerWidth + 1).length,
    headH: Math.round(head.getBoundingClientRect().height),
    asideRight: Math.round(as.getBoundingClientRect().right),
    asideH: Math.round(as.getBoundingClientRect().height),
    asideTxt: as.textContent, benT: document.querySelector('#benH span:last-child').textContent,
    note: document.querySelector('#benNote').textContent,
    ctaNext: document.querySelector('#ctaNext').textContent,
    lang: document.documentElement.lang};
}"""

GEO_MON = {"generated_at": "2026-12-14T06:00:00+09:00", "sites": []}
GEO_AUDIT = {"ok": True, "at": "2026-12-14T15:00:00+09:00",
             "site": {"url": "https://sekorea.co.kr", "reachable": True},
             "score": {"value": 62, "grade": "C",
                       "breakdown": [{"key": k, "points": p, "max": 5,
                                      "status": "pass" if p == 5 else "partial" if p else "fail"}
                                     for k, p in [("robots", 5), ("crawler", 5), ("sitemap", 0), ("llms", 0),
                                                  ("jsonld", 5), ("jsonld_entity", 5), ("faq", 0), ("jsonld_faq", 0),
                                                  ("meta", 5), ("og", 5), ("title", 5), ("description", 5),
                                                  ("h1", 5), ("canonical", 0), ("body", 5), ("contact", 5)]]}}


def serve():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT)
    handler.log_message = lambda *a, **k: None
    httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, "http://127.0.0.1:%d" % port


httpd, local_base = serve() if not BASE else (None, None)
base = (BASE or local_base).rstrip("/")
url = base + Q
pub_url = base + PUB_Q

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
    ctx = b.new_context(viewport={"width": 1440, "height": 900})
    if not BASE:
        ctx.route("**/data/geo-monitor.json*", lambda r: r.fulfill(
            status=200, content_type="application/json", headers={"access-control-allow-origin": "*"},
            body=json.dumps(GEO_MON, ensure_ascii=False)))
        ctx.route("**/v1/geo/audit", lambda r: r.fulfill(
            status=200, content_type="application/json", headers={"access-control-allow-origin": "*"},
            body=json.dumps(GEO_AUDIT, ensure_ascii=False)))
    pg = ctx.new_page()
    errs = []
    pg.on("console", lambda m: errs.append("console.%s: %s" % (m.type, m.text[:200])) if m.type == "error" else None)
    pg.on("pageerror", lambda e: errs.append("pageerror: %s" % str(e)[:200]))

    # ── 1440 기업 ────────────────────────────────
    pg.goto(url, wait_until="load")
    pg.wait_for_timeout(2200)
    d = pg.evaluate(MEASURE)
    report["d1440"] = d
    check("1440: 카드 4장", len(d["cards"]) == 4, len(d["cards"]))
    check("1440: 가로 넘침 0", d["over"] == 0, d["over"])
    check("1440: 텍스트 잘림 0", not d["clipped"], d["clipped"][:3])
    check("1440: 제목", d["benT"].strip() == "정식 연동 시 우리 회사가 바로 얻는 4가지", d["benT"])
    check("1440: 부제 한 줄", d["asideTxt"].startswith("복잡한 개발 없이"), d["asideTxt"])
    check("1440: ① 카드 문구", d["cards"][0]["t"] == "밤 10시·주말 문의도 3초 응대", d["cards"][0]["t"])
    check("1440: ② 카드 문구", d["cards"][1]["t"] == "단순 문의 80%는 AI가 끝내고, 돈 되는 건만 보고", d["cards"][1]["t"])
    check("1440: ③ 카드 문구", d["cards"][2]["t"] == "담당자 바뀌어도 상담·계약 이력 100% 보존", d["cards"][2]["t"])
    check("1440: ④ 카드 문구", d["cards"][3]["t"] == "회사 자료 1개만 주시면 오늘 바로 가동", d["cards"][3]["t"])
    check("1440: CTA 다음 행동 문구", "에스이코리아" in d["ctaNext"] and "착신전환" in d["ctaNext"], d["ctaNext"])
    pg.screenshot(path=OUT + "/10-benefits-1440-ko.png", full_page=True)
    pg.locator(".sec-ben").scroll_into_view_if_needed()
    pg.screenshot(path=OUT + "/11-benefits-viewport-1440-ko.png")

    # ── 5개국어 ──────────────────────────────────
    langs = {}
    for lg in ["ko", "en", "ja", "vi", "zh"]:
        pg.select_option("#langSelect", lg)
        pg.wait_for_timeout(350)
        m = pg.evaluate(MEASURE)
        langs[lg] = {"over": m["over"], "clipped": len(m["clipped"]), "benT": m["benT"][:60],
                     "titles": [c["t"][:40] for c in m["cards"]], "note": m["note"][:60],
                     "cta": m["ctaNext"][:80], "lang": m["lang"]}
        check("언어 %s: 넘침 0·잘림 0" % lg, m["over"] == 0 and not m["clipped"], m["clipped"][:2])
        check("언어 %s: 제목 번역" % lg, m["lang"] == lg and len(m["cards"]) == 4 and m["benT"] and m["benT"] != "benT", m["benT"])
        if lg == "en":
            pg.locator(".sec-ben").scroll_into_view_if_needed()
            pg.screenshot(path=OUT + "/12-benefits-1440-en.png")
    report["langs"] = langs
    check("번역: 5개 언어 제목이 서로 다름",
          len({langs[k]["benT"] for k in langs}) == 5, {k: langs[k]["benT"] for k in langs})
    pg.select_option("#langSelect", "ko")
    pg.wait_for_timeout(300)

    # ── 모바일 폭 ────────────────────────────────
    mob = {}
    for w in (390, 360, 320):
        pg.set_viewport_size({"width": w, "height": 844})
        pg.wait_for_timeout(450)
        m = pg.evaluate(MEASURE)
        mob[w] = m
        check("%d: 가로 넘침 0" % w, m["over"] == 0, m["over"])
        check("%d: 텍스트 잘림 0" % w, not m["clipped"], m["clipped"][:3])
        check("%d: 카드가 화면 밖으로 안 나감" % w, m["cardsOutside"] == 0, m["cardsOutside"])
        check("%d: 제목·부제 줄 분리" % w, m["headH"] > 40 and m["asideRight"] <= w, (m["headH"], m["asideRight"]))
        pg.locator(".sec-ben").scroll_into_view_if_needed()
        pg.wait_for_timeout(200)
        pg.screenshot(path=OUT + "/2%d-benefits-%d-ko.png" % (0 if w == 390 else 1 if w == 360 else 2, w))
    report["mobile"] = {str(k): {"over": v["over"], "clipped": v["clipped"], "headH": v["headH"],
                                 "asideRight": v["asideRight"], "cards": v["cards"]} for k, v in mob.items()}

    # ── 공공(전주시청) ───────────────────────────
    pg.set_viewport_size({"width": 1440, "height": 900})
    pg.goto(pub_url, wait_until="load")
    pg.wait_for_timeout(1500)
    pj = pg.evaluate(MEASURE)
    report["public"] = pj
    check("공공: 카드 4장·넘침 0", len(pj["cards"]) == 4 and pj["over"] == 0, (len(pj["cards"]), pj["over"]))
    check("공공: 기관 제목", "기관" in pj["benT"], pj["benT"])
    check("공공: 매출 문구 없음", "매출" not in (pj["benT"] + pj["note"] + pj["ctaNext"] + json.dumps(pj["cards"], ensure_ascii=False)), pj["cards"])
    check("공공: 민원 문구", "민원" in json.dumps(pj["cards"], ensure_ascii=False), pj["cards"][1]["t"])
    pg.screenshot(path=OUT + "/30-benefits-public-1440.png", full_page=True)
    pg.set_viewport_size({"width": 390, "height": 844})
    pg.wait_for_timeout(400)
    pm = pg.evaluate(MEASURE)
    check("공공 390: 넘침·잘림 0", pm["over"] == 0 and not pm["clipped"], pm["clipped"][:2])

    # ── 승인 모달 ────────────────────────────────
    pg.goto(url, wait_until="load")
    pg.wait_for_timeout(1200)
    pg.set_viewport_size({"width": 390, "height": 844})
    pg.click("#applyBtn")
    pg.wait_for_selector("#mName", timeout=8000)
    mm = pg.evaluate(MEASURE)
    check("승인 모달 390: 넘침 0", mm["over"] == 0, mm["over"])
    pg.click("[data-close]")

    check("콘솔 오류 0", len(errs) == 0, errs[:4])
    b.close()

if httpd:
    httpd.shutdown()

json.dump(report, open(OUT + "/report.json", "w"), ensure_ascii=False, indent=1)
print("\n" + ("OK" if report["ok"] else "FAILED"), sum(1 for c in report["checks"] if c["pass"]), "/", len(report["checks"]))
sys.exit(0 if report["ok"] else 1)
