import asyncio, os, json, urllib.request
os.environ["LD_LIBRARY_PATH"] = "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu"
from playwright.async_api import async_playwright

CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
OUT = "/workspace/work/cs-aidodo/.qa"
API = "https://api.aidodo.kr"
os.makedirs(OUT, exist_ok=True)


def post(path, body):
    req = urllib.request.Request(API + path, data=json.dumps(body).encode(), headers={"content-type": "application/json", "origin": "https://cs.aidodo.kr"}, method="POST")
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.status, json.loads(r.read().decode())


async def main():
    rep = {}
    # ── 1) API: 전담 에이전트 1차 응대
    st, d1 = post("/v1/cs/chat", {"site": "kamf", "lang": "ko", "agent_id": "kamf", "message": "우리 가게 예약 문의를 AI가 받아줄 수 있나요?"})
    rep["step1"] = {"status": st, "agent": d1["agent"]["id"], "agent_name": d1["agent"]["name_ko"], "source": d1["source"],
                    "reply": d1["reply"]["paragraphs"][0]["text"][:160], "approval": d1["intent"]["needs_owner_approval"]}
    # ── 2) API: 복합 질문 → 매니저 조율 + B2B/Pay
    st, d2 = post("/v1/cs/chat", {"site": "kamf", "lang": "ko", "agent_id": "kamf", "message": "해외 바이어 발굴이랑 결제 수수료도 알고 싶어요"})
    rep["step2"] = {"status": st, "agent": d2["agent"]["id"], "source": d2["source"],
                    "first_paragraph": d2["reply"]["paragraphs"][0]["text"][:240],
                    "picks": [(p["code"], p["name"]) for p in d2["recommended_platforms"]],
                    "category": d2["intent"]["category"], "approval": d2["intent"]["needs_owner_approval"]}
    # ── 3) API: 환불/예외 할인 → 대표 승인
    st, d3 = post("/v1/cs/chat", {"site": "pay", "lang": "ko", "agent_id": "pay", "message": "결제 환불해 주세요. 예외 할인도 해주세요."})
    rep["step3_chat"] = {"status": st, "agent": d3["agent"]["id"], "category": d3["intent"]["category"],
                         "approval": d3["intent"]["needs_owner_approval"], "reason": d3["intent"]["approval_reason"]}
    st, c3 = post("/v1/cs/consultations", {"site": "pay", "lang": "ko", "category": "고객 민원", "agent_id": "complaint",
                                            "summary": "[검증] 결제 환불과 예외 할인을 요청합니다.", "customer_name": "QA 협업검증",
                                            "customer_contact": "qa-collab@example.com", "recommended_platforms": ["pay"]})
    rep["step3_intake"] = {"status": st, "receipt": c3.get("receipt_no"), "id": c3.get("id"), "state": c3.get("status"), "approval": c3.get("needs_owner_approval")}

    # ── UI: ?site=kamf 진입 → 1차 응대 → 복합 질문 → 접수
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        ctx = await b.new_context(viewport={"width": 1440, "height": 900}, locale="ko-KR")
        pg = await ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
        pg.on("console", lambda m: errs.append("console:" + m.text[:160]) if m.type == "error" else None)
        await pg.goto("https://cs.aidodo.kr/?site=kamf", wait_until="networkidle", timeout=60000)
        await pg.wait_for_timeout(600)
        rep["ui_entry"] = {"agent": await pg.inner_text("#agentName"), "site": await pg.input_value("#siteSelect"),
                            "greeting": (await pg.inner_text("#chatLog"))[:120]}
        await pg.screenshot(path=f"{OUT}/20-kamf-entry.png", full_page=True)
        await pg.fill("#chatInput", "해외 바이어 발굴이랑 결제 수수료도 알고 싶어요")
        await pg.click("#composer .send")
        await pg.wait_for_timeout(12000)
        rep["ui_step2"] = {"botText": (await pg.inner_text(".msg.bot:last-of-type"))[:700],
                            "cards": await pg.eval_on_selector_all(".rec-card h4", "els => els.map(e => e.innerText)"),
                            "agentHeader": await pg.inner_text("#agentName")}
        await pg.screenshot(path=f"{OUT}/21-kamf-collab.png", full_page=True)
        await pg.fill("#chatInput", "결제 환불해 주세요. 예외 할인도 해주세요.")
        await pg.click("#composer .send")
        await pg.wait_for_timeout(12000)
        rep["ui_step3"] = {"botText": (await pg.inner_text(".msg.bot:last-of-type"))[:600],
                            "tags": await pg.eval_on_selector_all(".msg.bot:last-of-type .tag", "els => els.map(e => e.innerText)")}
        await pg.screenshot(path=f"{OUT}/22-kamf-approval.png", full_page=True)
        rep["ui_errors"] = errs
        await ctx.close()
        await b.close()
    print(json.dumps(rep, ensure_ascii=False, indent=1)[:6000])

asyncio.run(main())
