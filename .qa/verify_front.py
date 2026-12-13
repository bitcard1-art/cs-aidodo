import asyncio, os, json, sys
os.environ["LD_LIBRARY_PATH"] = "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu"
from playwright.async_api import async_playwright

CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
BASE = "https://cs.aidodo.kr/"
OUT = "/workspace/work/cs-aidodo/.qa"
os.makedirs(OUT, exist_ok=True)

OVERFLOW_JS = """() => {
  const bad = [];
  document.querySelectorAll('body *').forEach(el => {
    const r = el.getBoundingClientRect();
    if (r.width > 0 && (r.right > window.innerWidth + 1.5 || r.left < -1.5)) {
      if (getComputedStyle(el).position !== 'fixed') bad.push((el.tagName + '.' + (el.className || '')).slice(0, 80));
    }
  });
  return { scrollW: document.documentElement.scrollWidth, innerW: window.innerWidth, bad: bad.slice(0, 8) };
}"""

async def main():
    report = {"desktop": {}, "mobile": {}, "langs": {}, "console": [], "errors": [], "net": []}
    async with async_playwright() as p:
        browser = await p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        ctx = await browser.new_context(viewport={"width": 1440, "height": 900}, locale="ko-KR")
        page = await ctx.new_page()
        page.on("console", lambda m: report["console"].append({"type": m.type, "text": m.text[:300]}) if m.type in ("error", "warning") else None)
        page.on("pageerror", lambda e: report["errors"].append(str(e)[:300]))
        page.on("requestfailed", lambda r: report["net"].append({"url": r.url[:160], "err": str(r.failure)[:120]}))
        api_status = {}
        page.on("response", lambda r: api_status.__setitem__(r.url.split("?")[0], r.status) if "/v1/cs/" in r.url else None)

        await page.goto(BASE + "?site=geo", wait_until="networkidle", timeout=60000)
        await page.wait_for_timeout(800)
        report["desktop"]["title"] = await page.title()
        report["desktop"]["greeting"] = (await page.inner_text("#chatLog"))[:160]
        report["desktop"]["agent"] = await page.inner_text("#agentName")
        report["desktop"]["site"] = await page.input_value("#siteSelect")
        report["desktop"]["lang"] = await page.input_value("#langSelect")
        report["desktop"]["langOptions"] = await page.eval_on_selector_all("#langSelect option", "els => els.map(e => e.value)")
        report["desktop"]["overflow"] = await page.evaluate(OVERFLOW_JS)
        await page.screenshot(path=f"{OUT}/01-desktop-ko-consult.png", full_page=True)

        # 채팅 1회
        await page.fill("#chatInput", "ChatGPT가 우리 가게를 추천하게 만들 수 있나요? 진단 비용은 얼마인가요?")
        await page.click("#composer .send")
        await page.wait_for_selector(".msg.bot .bubble p", timeout=45000)
        await page.wait_for_timeout(2500)
        bots = await page.eval_on_selector_all(".msg.bot", "els => els.length")
        report["desktop"]["botMsgs"] = bots
        report["desktop"]["replyText"] = (await page.inner_text(".msg.bot:last-of-type"))[:400]
        report["desktop"]["priceBox"] = await page.eval_on_selector_all(".price-box p", "els => els.map(e => e.innerText)")
        await page.screenshot(path=f"{OUT}/02-desktop-ko-chat.png", full_page=True)
        report["desktop"]["apiStatus"] = dict(api_status)

        # 접수 모달
        await page.click("#openIntake")
        await page.wait_for_selector("#intakeModal.open")
        await page.fill("#inName", "QA 검증 (cs.aidodo.kr)")
        await page.fill("#inContact", "qa-cs@example.com")
        await page.fill("#inBody", "[검증] GEO 진단 절차와 준비물을 알고 싶습니다.")
        await page.click("#submitIntake")
        await page.wait_for_selector(".receipt .no", timeout=30000)
        report["desktop"]["receipt"] = await page.inner_text(".receipt .no")
        report["desktop"]["receiptStatus"] = await page.inner_text(".receipt")
        await page.screenshot(path=f"{OUT}/03-desktop-ko-receipt.png", full_page=True)
        await page.click("#closeIntake")
        await page.wait_for_timeout(400)
        report["desktop"]["sessionIntake"] = await page.inner_text("#sessIntake")
        report["desktop"]["apiStatus2"] = dict(api_status)

        # 에이전트 · TRACE · GEO 탭
        await page.click("nav.tabs button[data-view='agents']")
        await page.wait_for_timeout(400)
        report["desktop"]["agentCards"] = await page.eval_on_selector_all(".agent-card", "els => els.length")
        await page.screenshot(path=f"{OUT}/04-desktop-ko-agents.png", full_page=True)
        await page.click("nav.tabs button[data-view='trace']")
        await page.wait_for_timeout(400)
        await page.screenshot(path=f"{OUT}/05-desktop-ko-trace.png", full_page=True)
        await page.click("nav.tabs button[data-view='geo']")
        await page.wait_for_timeout(400)
        await page.screenshot(path=f"{OUT}/06-desktop-ko-geo.png", full_page=True)
        await page.click("nav.tabs button[data-view='consult']")

        # 언어 전환
        for lang, shot in [("en", "07-desktop-en"), ("ja", "08-desktop-ja"), ("vi", None), ("zh", None), ("ko", None)]:
            await page.select_option("#langSelect", lang)
            await page.wait_for_timeout(700)
            label = await page.inner_text("nav.tabs button[data-view='consult']")
            greet = (await page.inner_text("#chatLog"))[:80]
            ov = await page.evaluate(OVERFLOW_JS)
            report["langs"][lang] = {"tab": label.strip(), "greet": greet, "overflow": ov["bad"]}
            if shot:
                await page.screenshot(path=f"{OUT}/{shot}.png", full_page=True)

        await ctx.close()

        # 모바일 390
        ctx2 = await browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, device_scale_factor=2, locale="ko-KR")
        page2 = await ctx2.new_page()
        page2.on("pageerror", lambda e: report["errors"].append("mobile:" + str(e)[:200]))
        page2.on("console", lambda m: report["console"].append({"type": "mobile-" + m.type, "text": m.text[:300]}) if m.type == "error" else None)
        await page2.goto(BASE + "?site=kamf", wait_until="networkidle", timeout=60000)
        await page2.wait_for_timeout(700)
        report["mobile"]["overflow"] = await page2.evaluate(OVERFLOW_JS)
        report["mobile"]["agent"] = await page2.inner_text("#agentName")
        report["mobile"]["headerH"] = await page2.evaluate("() => document.querySelector('header.top').getBoundingClientRect().height")
        await page2.screenshot(path=f"{OUT}/09-mobile-ko-consult.png", full_page=True)
        await page2.fill("#chatInput", "가게를 운영하는데 예약 문의를 AI가 받아줄 수 있나요?")
        await page2.click("#composer .send")
        await page2.wait_for_timeout(6000)
        report["mobile"]["bots"] = await page2.eval_on_selector_all(".msg.bot", "els => els.length")
        report["mobile"]["overflowAfter"] = await page2.evaluate(OVERFLOW_JS)
        await page2.screenshot(path=f"{OUT}/10-mobile-ko-chat.png", full_page=True)
        await page2.click("#openIntake")
        await page2.wait_for_selector("#intakeModal.open")
        await page2.wait_for_timeout(300)
        report["mobile"]["modalOverflow"] = await page2.evaluate(OVERFLOW_JS)
        await page2.screenshot(path=f"{OUT}/11-mobile-ko-intake.png")
        await ctx2.close()
        await browser.close()

    print(json.dumps(report, ensure_ascii=False, indent=1)[:6000])

asyncio.run(main())
