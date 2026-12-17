"""cs.aidodo.kr 로컬 검증 — FAQ 추가·접수 힌트·위젯 FAQ 링크가 화면을 깨지 않는지.

1440×900 · 390×844 두 폭에서 콘솔 오류 0 · 가로 넘침 0 · FAQ 9문항 · 힌트 노출 · 위젯 링크를 확인한다.
"""
import json
import os
import subprocess
import sys
import time

os.environ["LD_LIBRARY_PATH"] = "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu"
from playwright.sync_api import sync_playwright

CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
ROOT = "/workspace/work/cs-aidodo"
OUT = "/workspace/work/cs-aidodo/.qa/csimprove"
PORT = 8931

OVER = """() => {
  const bad=[]; document.querySelectorAll('body *').forEach(el=>{const r=el.getBoundingClientRect();
    if(r.width>0 && (r.right>window.innerWidth+1.5||r.left<-1.5)){ if(getComputedStyle(el).position!=='fixed') bad.push((el.tagName+'.'+(el.className||'')).slice(0,60)); }});
  return {scrollW:document.documentElement.scrollWidth, innerW:window.innerWidth, bad:bad.slice(0,6)};
}"""


def main():
    os.makedirs(OUT, exist_ok=True)
    srv = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT), "--bind", "127.0.0.1"], cwd=ROOT,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1.5)
    rep = {"console": [], "errors": [], "runs": {}}
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
            for w, h, tag in ((1440, 900, "desktop"), (390, 844, "mobile")):
                ctx = b.new_context(viewport={"width": w, "height": h}, locale="ko-KR",
                                    is_mobile=(tag == "mobile"), has_touch=(tag == "mobile"))
                pg = ctx.new_page()
                pg.on("console", lambda m: rep["console"].append(m.text[:200]) if m.type == "error" else None)
                pg.on("pageerror", lambda e: rep["errors"].append(str(e)[:200]))
                pg.goto(f"http://127.0.0.1:{PORT}/index.html", wait_until="networkidle", timeout=30000)
                r = {}
                r["faq_h3"] = pg.eval_on_selector_all("#faq h3", "els => els.map(e => e.innerText)")
                r["lead"] = pg.inner_text("#faq .section-head .muted")
                r["overflow"] = pg.evaluate(OVER)
                # 접수 모달
                pg.evaluate("() => document.getElementById('intakeModal').classList.add('open')")
                pg.wait_for_timeout(300)
                r["hint_ko"] = pg.inner_text('[data-i18n="catHint"]')
                r["cat_options"] = pg.eval_on_selector_all("#inCat option", "els => els.length")
                pg.screenshot(path=f"{OUT}/{tag}-intake.png")
                pg.evaluate("() => document.getElementById('intakeModal').classList.remove('open')")
                # 언어 전환
                pg.select_option("#langSelect", "en")
                pg.wait_for_timeout(600)
                r["hint_en"] = pg.inner_text('[data-i18n="catHint"]')
                pg.screenshot(path=f"{OUT}/{tag}-en.png", full_page=(tag == "desktop"))
                rep["runs"][tag] = r
                # 위젯 (호스트 페이지에 붙여 확인)
                ctx2 = b.new_context(viewport={"width": w, "height": h}, is_mobile=(tag == "mobile"),
                                     has_touch=(tag == "mobile"))
                pg2 = ctx2.new_page()
                pg2.on("pageerror", lambda e: rep["errors"].append("widget:" + str(e)[:200]))
                pg2.set_content(
                    f"<html><body style='margin:0;height:1200px'><script src='http://127.0.0.1:{PORT}/widget.js' data-site='kamf'></script></body></html>"
                )
                pg2.wait_for_timeout(1200)
                pg2.evaluate("() => window.AIDODOCS && window.AIDODOCS.open()")
                pg2.wait_for_timeout(500)
                wrep = {}
                wrep["foot_links"] = pg2.evaluate(
                    "() => Array.from(document.querySelector('[data-aidodo-cs]').shadowRoot.querySelectorAll('.foot .link')).map(e => (e.innerText||'').trim() + '|' + (e.getAttribute('href')||''))"
                )
                wrep["overflow"] = pg2.evaluate(
                    "() => { const r = document.querySelector('[data-aidodo-cs]').shadowRoot.querySelector('.panel'); const b = r.getBoundingClientRect(); return {panelW: Math.round(b.width), right: Math.round(window.innerWidth - b.right)} }"
                )
                pg2.screenshot(path=f"{OUT}/{tag}-widget.png")
                rep["runs"][tag + "_widget"] = wrep
                ctx.close()
                ctx2.close()
            b.close()

        ok = (
            len(rep["runs"]["desktop"]["faq_h3"]) == 9
            and len(rep["runs"]["mobile"]["faq_h3"]) == 9
            and "아홉" in rep["runs"]["desktop"]["lead"]
            and "Quote request" in rep["runs"]["desktop"]["hint_en"]
            and not rep["console"] and not rep["errors"]
            and rep["runs"]["desktop"]["overflow"]["bad"] == []
            and rep["runs"]["mobile"]["overflow"]["bad"] == []
            and any("cs.aidodo.kr/#faq" in x for x in rep["runs"]["desktop_widget"]["foot_links"])
            and any("cs.aidodo.kr/#faq" in x for x in rep["runs"]["mobile_widget"]["foot_links"])
        )
        rep["verdict"] = "PASS" if ok else "FAIL"
        print(json.dumps(rep, ensure_ascii=False, indent=1))
        return 0 if ok else 1
    finally:
        srv.terminate()


if __name__ == "__main__":
    sys.exit(main())
