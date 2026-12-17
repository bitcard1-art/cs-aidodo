#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cs_self_improve.py — cs.aidodo.kr CS 에스컬레이션 감소 루프 (재귀 개선 4단계)

    수집 → 진단 → 처방·패치 → 측정

1) 수집  GET https://api.aidodo.kr/v1/admin/cs/summary  (+ 저장된 JSON)
   · needs_owner_approval · in_progress · 고객 민원 건, by_status / by_agent / by_category
2) 진단  사람에게 가야 마땅한 건(결제·계약·환불 확정·예외 견적·민원 보상)과
   안내 부족·분류 오류·규칙 오탐으로 불필요하게 넘어간 건을 나눈다.
3) 처방  불필요한 유형에 대해 cs.aidodo.kr 의 공개 지식(FAQ·JSON-LD·llms.txt·llms-full.txt)과
   접수 화면 1차 안내 문구 보강 패치를 만든다. 기본은 dry-run, --apply 일 때만 work/cs-aidodo/ 안을 고친다.
   · 중복 방지: 같은 key/질문은 두 번 넣지 않는다(재실행 멱등).
   · 사실 훼손 방지: 답변에 새 숫자를 만들지 않고(공개 문서에 있는 숫자만), 보장·최상급 문구를 금지한다.
4) 측정  기준선 대비 '1차 해결 가능(auto_resolved 가능) 커버리지(%)' 변화를 CS_IMPROVE_LOG.md 에 남긴다.

사용:
    python3 scripts/cs_self_improve.py                 # 수집·진단·처방 미리보기 (파일 수정 없음)
    python3 scripts/cs_self_improve.py --json          # 같은 내용을 JSON으로
    python3 scripts/cs_self_improve.py --input f.json  # 저장된 summary로 오프라인 실행
    python3 scripts/cs_self_improve.py --apply         # 패치 적용 + CS_IMPROVE_LOG.md 기록
    python3 scripts/cs_self_improve.py --apply --no-structure   # 구조 패치(접수 힌트·위젯 FAQ 링크) 제외
    python3 scripts/cs_self_improve.py --verify        # 등록된 지식이 공개 파일에 실제 반영됐는지 확인
    python3 scripts/cs_self_improve.py --selftest      # 모의 에스컬레이션 3종으로 루프 실측 검증(임시 사본)

환경:
    PLATFORM_ADMIN_KEY  api.aidodo.kr 어드민 키(읽기). 없으면 --input 또는 --selftest 만 동작한다.
"""

from __future__ import annotations

import argparse
import datetime as dt
import html as _html
import json
import os
import re
import shutil
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

# ── 경로 ─────────────────────────────────────────────────────────────
ROOT = Path(__file__).resolve().parent.parent          # work/cs-aidodo
KB_REL = Path("assets") / "cs-kb.json"
LOG_REL = Path("CS_IMPROVE_LOG.md")
SURFACES = ("index.html", "llms.txt", "llms-full.txt", "widget.js")
API_BASE = "https://api.aidodo.kr"
KST = dt.timezone(dt.timedelta(hours=9))
SCHEMA = 1

# ── 의도 사전 ────────────────────────────────────────────────────────
# match: 모두 만족해야 하는 정규식 목록(AND). 위에서부터 먼저 맞는 것을 쓴다(구체 → 일반).
# kind: quote | info | refund_procedure | refund_request | exception | cancellation | contract | complaint | other
# requires_owner: 사람이 결정해야 마땅한 건(패치 대상 아님).
INTENTS = [
    {
        "id": "exception_price",
        "label": "할인·특가·면제 등 예외 견적",
        "kind": "exception",
        "requires_owner": True,
        "match": [r"할인|특가|면제|감액|단가\s*(?:조정|협의|할인)|discount|waiv"],
        "probe": [],
        "playbook": None,
    },
    {
        "id": "refund_procedure",
        "label": "결제 환불 절차 문의",
        "kind": "refund_procedure",
        "requires_owner": False,
        "match": [r"환불|refund", r"절차|어떻게|방법|가능한가|되나요|알려|문의|궁금|how"],
        "probe": [["환불"], ["접수"], ["담당"]],
        "playbook": "pay-refund-procedure",
    },
    {
        "id": "refund_request",
        "label": "환불 요청·확정",
        "kind": "refund_request",
        "requires_owner": True,
        "match": [r"환불|refund"],
        "probe": [],
        "playbook": None,
    },
    {
        "id": "cancellation",
        "label": "해지·탈퇴 요청",
        "kind": "cancellation",
        "requires_owner": True,
        "match": [r"해지|탈퇴|해약|구독\s*취소|terminat|cancel\s*(?:my\s*)?(?:account|subscription)"],
        "probe": [],
        "playbook": None,
    },
    {
        "id": "contract",
        "label": "계약 체결·발주 확정",
        "kind": "contract",
        "requires_owner": True,
        "match": [r"계약", r"체결|확정|진행|서명|발주|sign"],
        "probe": [],
        "playbook": None,
    },
    {
        "id": "complaint_damage",
        "label": "피해 보상·불만 민원",
        "kind": "complaint",
        "requires_owner": True,
        "match": [r"보상|배상|피해|불만|소보원|환급\s*요구|compensat"],
        "probe": [],
        "playbook": None,
    },
    {
        "id": "b2b_non_custody",
        "label": "B2B 비수탁·대금 보관(에스크로) 문의",
        "kind": "info",
        "requires_owner": False,
        "match": [r"비수탁|에스크로|대금.{0,8}보관|선금|escrow|non-?custod"],
        "probe": [["비수탁"], ["보관"]],
        "playbook": "b2b-non-custody",
    },
    {
        "id": "kamf_search_limit",
        "label": "KAMF 매장 검색·노출 제한 문의",
        "kind": "info",
        "requires_owner": False,
        "match": [r"매장|가게|store", r"검색|노출|안\s*나|나오지|보이지|listing"],
        "probe": [["매장"], ["검색"], ["연동"]],
        "playbook": "kamf-store-visibility",
    },
    {
        "id": "quote_krsys_offline",
        "label": "케이알시스 오프라인 제품(지방세 무인수납기 등) 견적·납품",
        "kind": "quote",
        "requires_owner": False,
        "match": [r"무인\s*수납기|무인\s*발급기|무인\s*민원|지방세\s*무인|키오스크|kiosk"],
        "probe": [["무인수납기"]],
        "playbook": "krsys-offline-quote",
    },
    {
        "id": "quote_generic",
        "label": "일반 견적·도입 문의",
        "kind": "quote",
        "requires_owner": False,
        "match": [r"견적|사양서|납품|도입\s*(?:문의|요청|검토)|quote|proposal|rfq"],
        "probe": [["견적"], ["승인"], ["영업기회"]],
        "playbook": "quote-routing",
    },
]

INTENT_BY_ID = {i["id"]: i for i in INTENTS}

# ── 처방 문안(playbook) ──────────────────────────────────────────────
# 근거: evidence 의 source 는 공개 문서 주소 또는 이 저장소의 파일·API 응답이다.
# 답변은 공개 안내에 적힌 사실만 옮겨 적는다(새 숫자·보장 문구 금지).
PLAYBOOK = {
    "quote-routing": {
        "intent_id": "quote_generic",
        "question": {
            "ko": "일반 견적·도입 문의도 대표 승인을 받아야 하나요?",
            "en": "Does a normal quote or adoption enquiry need the owner's approval?",
        },
        "answer": {
            "ko": "아니요. 일반 견적·도입 문의는 '견적 요청 (영업기회)'으로 접수되어 담당 영업이 조건을 확인해 1차 회신합니다. 대표 최종 승인으로 올리는 것은 고객 민원·환불·해지·계약과 할인·특가·면제 같은 예외 조건의 견적입니다.",
            "en": "No. A normal quote or adoption enquiry is logged as a quote request (sales opportunity) and answered first by the responsible sales desk. Only complaints, refunds, cancellations, contracts and exceptional quotes (discounts, special prices, waivers) go to the owner's final approval.",
        },
        "evidence": [
            {"fact": "대표 최종 승인 대상 = 민원·환불·해지·계약·예외 견적", "source": "llms.txt §4 접수 · 상태 · 승인 규칙"},
            {"fact": "분류에 '견적 요청 (영업기회)'이 있음", "source": "llms.txt §1 의도 분류 · index.html CATEGORIES"},
        ],
        # 이 문안은 '일반 견적은 대표 승인 없이 1차 회신'을 약속하므로,
        # 서버 규칙이 그렇게 동작할 때만 공개한다(프로브로 확인).
        "claims_no_approval": True,
    },
    "krsys-offline-quote": {
        "intent_id": "quote_krsys_offline",
        "question": {
            "ko": "지방세 무인수납기 같은 케이알시스 제품 견적도 여기서 받나요?",
            "en": "Can I request a quote here for KRSYS products such as local-tax payment kiosks?",
        },
        "answer": {
            "ko": "받습니다. AIDODO 열 개 플랫폼 밖의 케이알시스 제품·구축 문의도 이 창구에서 접수하며, 분류는 '견적 요청 (영업기회)'입니다. 제품명, 수량, 설치 장소, 희망 시기를 적어 주시면 담당 영업이 사양과 납품·설치 일정을 확인해 회신합니다. 이 창구는 확정 견적가를 약속하지 않습니다.",
            "en": "Yes. KRSYS products outside the ten AIDODO platforms are accepted here and logged as a quote request (sales opportunity). Tell us the product, quantity, installation site and preferred timing; the responsible sales desk confirms specifications and the delivery and installation schedule. This channel does not promise a final price.",
        },
        "evidence": [
            {"fact": "MCP로 접수된 지방세 무인수납기 견적 요청이 영업기회(OPP-)로 등록됨", "source": "GET /v1/admin/cs/summary — CS-20261216-0003·0013·0014·0015·0017·0018 owner_note"},
            {"fact": "가격은 공개 표기만 쓰고 확정 견적이 아님", "source": "llms.txt §6 가격 안내 원칙"},
        ],
    },
    "b2b-non-custody": {
        "intent_id": "b2b_non_custody",
        "question": {
            "ko": "B2B 거래 대금을 AIDODO가 보관(에스크로)해 주나요?",
            "en": "Does AIDODO hold B2B trade payments in escrow?",
        },
        "answer": {
            "ko": "아니요. AIDODO와 AIDODO Pay는 비수탁으로 고객의 대금을 보관·수취하지 않습니다. B2B 데스크는 재고·창고·선금이 없고, 대금은 바이어와 공급사가 직접 주고받으며 데스크는 성사된 거래의 FOB 금액으로 보수받습니다. 대금 보호가 필요하면 L/C나 제3자 에스크로를 계약 조건으로 합의하도록 안내하며, 최종 매매계약·품질·선적·결제 이행의 책임은 거래 당사자에게 있습니다.",
            "en": "No. AIDODO and AIDODO Pay are non-custodial: they never hold or collect customer funds. The B2B desk keeps no stock, warehouse or advance payment; buyer and supplier pay each other directly, and the desk is paid on the FOB value of completed deals. If payment protection is needed, agree an L/C or third-party escrow in the contract; final responsibility for the sales contract, quality, shipment and payment lies with the trading parties.",
        },
        "evidence": [
            {"fact": "재고 0 · 창고 0 · 선금 0, 대금은 당사자 간 직접, AIDODO·Pay는 비수탁으로 대금 미보관", "source": "https://b2b.aidodo.kr/llms.txt (운영 모델 · 2단계 대금 보호)"},
            {"fact": "법적 책임 한계 — 직접 수출입 당사자·지급보증기관·대금 수탁기관이 아님", "source": "https://b2b.aidodo.kr/llms.txt (법적 책임 한계)"},
        ],
    },
    "kamf-store-visibility": {
        "intent_id": "kamf_search_limit",
        "question": {
            "ko": "KAMF에서 우리 매장이 검색되지 않는 이유는 무엇인가요?",
            "en": "Why is my store not showing up in KAMF search?",
        },
        "answer": {
            "ko": "첫 화면 디렉터리는 AIDODO 통합 DB 목록이고, 매장 카드·플레이스는 사장님이 매장을 연동(1클릭 동의)한 뒤에만 열립니다. 연동 전에는 통합 DB 값만 보이고 메뉴·영업시간·예약은 '미등록'으로 표시됩니다. AIDODO 통합 계정으로 사장님 로그인 후 매장 정보 입력과 공개 항목 동의를 마치면 카드와 AI 안내가 열립니다. 확인되지 않은 조건은 추측해 표시하지 않으며, 검색 순위·노출은 보장하지 않습니다.",
            "en": "The directory lists the AIDODO master database; a store card and place page open only after the owner links the store with one-click consent. Before linking, only master-database values appear and menu, hours and booking show as 'not registered'. Sign in with the AIDODO account, enter the store information and consent to the public fields, and the card and AI guidance open. Unverified attributes are never guessed, and search ranking is not guaranteed.",
        },
        "evidence": [
            {"fact": "매장 카드·플레이스는 사장님이 연동한 뒤에만 열림, 연동 전에는 통합 DB 값만", "source": "https://kamf.aidodo.kr/llms.txt (화면 구조 · 동의 모델)"},
            {"fact": "확인되지 않은 조건은 '매장 확인 정보에 없는 조건'으로 알리고 순위를 보장하지 않음", "source": "https://kamf.aidodo.kr/llms.txt (문장 검색의 범위 · 한계 표기)"},
        ],
    },
    "pay-refund-procedure": {
        "intent_id": "refund_procedure",
        "question": {
            "ko": "결제한 건의 환불은 어떻게 요청하나요?",
            "en": "How do I request a refund for a payment?",
        },
        "answer": {
            "ko": "AIDODO Pay는 현재 참조 구현·시범 단계로, 이 창구를 통한 실자금 결제·정산은 없습니다. 실제 결제가 일어난 건의 환불은 이 창구에 접수해 주시면 담당이 결제 수단과 계약 조건을 확인해 처리 여부를 회신합니다. 접수만으로 환불이 확정되지는 않으며, 카드사·결제 파트너 정책에 따라 처리 시점이 달라집니다.",
            "en": "AIDODO Pay is currently a reference implementation and pilot, so no real-money payment or settlement runs through this channel. For a payment that actually occurred, file the request here and the responsible desk checks the payment method and contract terms and replies whether it can be processed. A request alone does not confirm a refund, and timing depends on the card issuer and payment partner.",
        },
        "evidence": [
            {"fact": "AIDODO Pay는 참조 구현·시범(Mock) 단계, 실자금 결제·정산 불가 (2026-12-17 기준)", "source": "https://pay.aidodo.kr/llms.txt"},
            {"fact": "환불·해지·계약은 대표 최종 승인 대상", "source": "llms.txt §4 접수 · 상태 · 승인 규칙"},
        ],
    },
}

# 구조 패치(1회성·멱등) — 접수 화면 분류 힌트 · 위젯 FAQ 링크
INTAKE_HINT = {
    "ko": "견적·도입·기술 문의는 '견적 요청 (영업기회)'·'기술지원'으로 접수해 주세요. 불만·보상·환불·해지·계약처럼 사람의 결정이 필요한 건은 '고객 민원'·'해지 요청'·'계약 의향'으로 접수하면 담당과 대표가 확인합니다.",
    "en": "For quotes, adoption or support, choose 'Quote request (opportunity)' or 'Technical support'. Where a person's decision is needed — complaints, compensation, refunds, cancellation, contracts — choose 'Complaint', 'Cancellation' or 'Contract intent'.",
    "ja": "見積・導入・技術のご相談は「見積依頼（商談）」・「技術サポート」でお受けします。苦情・補償・返金・解約・契約のように人の判断が必要な件は「苦情」・「解約依頼」・「契約意向」でお受けします。",
    "vi": "Với báo giá, triển khai hoặc hỗ trợ kỹ thuật, hãy chọn 'Yêu cầu báo giá (cơ hội)' hoặc 'Hỗ trợ kỹ thuật'. Các vấn đề cần người quyết định — khiếu nại, bồi thường, hoàn tiền, hủy, hợp đồng — chọn 'Khiếu nại', 'Yêu cầu hủy' hoặc 'Có ý định ký hợp đồng'.",
    "zh": "报价、导入、技术支持咨询请选择“报价请求（商机）”或“技术支持”。需要人工决定的事项——投诉、赔偿、退款、解约、合同——请选择“客户投诉”“解约请求”或“签约意向”。",
}
WIDGET_FAQ_LABEL = {
    "ko": "자주 묻는 질문",
    "en": "FAQ",
    "ja": "よくある質問",
    "vi": "Câu hỏi thường gặp",
    "zh": "常见问题",
}

BANNED_PHRASES = ["보장합니다", "보장한다", "보장드립니다", "보장해", "100%", "1위", "무조건", "즉시 환불", "최저가", "we guarantee", "guaranteed to", "guaranteed results"]
FAQ_LEAD_RE = re.compile(r"(상담 전에 가장 많이 확인하는 )([가-힣]+)( 가지입니다)")
KO_NUM = {7: "일곱", 8: "여덟", 9: "아홉", 10: "열", 11: "열한", 12: "열두", 13: "열세", 14: "열네", 15: "열다섯", 16: "열여섯"}
OUR_SECTION_RE = re.compile(r"^## \d+\.\s*자주 막히는 지점", re.M)


# ── 잡다한 도구 ──────────────────────────────────────────────────────
def now_kst() -> dt.datetime:
    return dt.datetime.now(KST)


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def esc(text: str) -> str:
    return _html.escape(text, quote=False)


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def strip_tags(text: str) -> str:
    return _html.unescape(re.sub(r"<[^>]+>", " ", text))


def blocks_of(text: str):
    """문단/문장 단위 블록 — 지식 커버리지 탐침(probe)을 한 블록 안에서 본다."""
    out = []
    for line in strip_tags(text).split("\n"):
        line = norm(line)
        if not line:
            continue
        out.extend(norm(s) for s in re.split(r"(?<=[.。])\s+", line) if norm(s))
    return out


# ── 수집 ─────────────────────────────────────────────────────────────
def fetch_summary(days: int = 90, key: str | None = None) -> dict:
    key = key or os.environ.get("PLATFORM_ADMIN_KEY", "")
    if not key:
        raise SystemExit("PLATFORM_ADMIN_KEY 가 없습니다. --input <저장된 summary.json> 으로 실행하세요.")
    url = f"{API_BASE}/v1/admin/cs/summary?days={days}"
    req = urllib.request.Request(url, headers={"x-admin-key": key, "accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as res:
            body = res.read().decode("utf-8")
            return json.loads(body)
    except urllib.error.HTTPError as err:
        raise SystemExit(f"GET {url} → HTTP {err.code} ({err.reason})")
    except urllib.error.URLError as err:
        raise SystemExit(f"GET {url} 실패 — {err.reason}")


def load_summary(args) -> tuple[dict, str]:
    if args.input:
        return json.loads(read(Path(args.input))), f"file:{args.input}"
    return fetch_summary(days=args.days, key=args.admin_key), f"{API_BASE}/v1/admin/cs/summary?days={args.days}"


def escalated_records(summary: dict) -> list[dict]:
    """승인 대기 + 처리 중 + 민원으로 넘어간 원장 행(중복 제거)."""
    cs = summary.get("cs") or {}
    rows, seen = [], set()

    def add(row, bucket):
        rid = str(row.get("id") or row.get("receipt_no") or "")
        if not rid or rid in seen:
            return
        if not (row.get("needs_owner_approval") or row.get("status") in ("needs_owner_approval", "in_progress") or row.get("category_code") == "complaint"):
            return
        seen.add(rid)
        rows.append({**row, "_bucket": bucket})

    for row in cs.get("pending_approval") or []:
        add(row, "pending_approval")
    for row in cs.get("recent") or []:
        add(row, "recent")
    for key in ("regulatory_certification", "procurement_bidding"):
        for row in (cs.get(key) or {}).get("recent") or []:
            add(row, key)
    rows.sort(key=lambda r: str(r.get("created_at") or ""))
    return rows


# ── 진단 ─────────────────────────────────────────────────────────────
def classify(record: dict) -> dict:
    text = norm(" ".join(str(record.get(k) or "") for k in ("summary", "customer_name", "category")))
    for intent in INTENTS:
        if all(re.search(p, text, re.I) for p in intent["match"]):
            return intent
    return {"id": "unclassified", "label": "미분류 문의", "kind": "other", "requires_owner": False, "probe": [], "playbook": None}


class Knowledge:
    """공개 지식 베이스 — 파일 본문 + 등록된 cs-kb 항목."""

    def __init__(self, root: Path):
        self.root = root
        self.register = self._load_register()
        self.raw = "\n".join(read(self._p(n)) for n in SURFACES if self._p(n).exists())
        self._blocks = blocks_of(self.raw)

    def _p(self, name: str) -> Path:
        return self.root / name

    def _load_register(self) -> dict:
        p = self.root / KB_REL
        if p.exists():
            try:
                data = json.loads(read(p))
                if isinstance(data, dict) and isinstance(data.get("entries"), list):
                    data.setdefault("runs", [])
                    data.setdefault("schema", SCHEMA)
                    return data
            except json.JSONDecodeError:
                raise SystemExit(f"{p} JSON 파싱 실패 — 손상된 등록부입니다.")
        return {"schema": SCHEMA, "site": "cs.aidodo.kr", "updated_at": None, "entries": [], "runs": []}

    def entries(self, intent_id: str | None = None) -> list[dict]:
        items = self.register.get("entries") or []
        return [e for e in items if intent_id is None or e.get("intent_id") == intent_id]

    def entry_live(self, entry: dict) -> bool:
        """등록 항목이 공개 파일 본문에 실제로 남아 있는지(드리프트 검사)."""
        q = (entry.get("question") or {}).get("ko") or ""
        a = (entry.get("answer") or {}).get("ko") or ""
        return bool(q) and q in self.raw and a[:40] in self.raw

    def probe_hit(self, intent: dict) -> bool:
        groups = intent.get("probe") or []
        if not groups:
            return False
        for block in self._blocks:
            if all(any(term in block for term in group) for group in groups):
                return True
        return False

    def covers(self, intent: dict, extra: list[dict] | None = None, assume_extra: bool = False) -> bool:
        for entry in self.entries(intent["id"]):
            if self.entry_live(entry):
                return True
        for entry in extra or []:
            if entry.get("intent_id") != intent["id"]:
                continue
            if assume_extra or self.entry_live(entry):
                return True
        return self.probe_hit(intent)


def redact(text: str) -> str:
    """공개 엔드포인트로 보내기 전 개인정보(메일·전화)를 가린다."""
    t = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "○○○@○○○", str(text or ""))
    t = re.sub(r"\b0\d{1,2}-?\d{3,4}-?\d{4}\b", "○", t)
    return norm(t)[:400]


def probe_chat(records: list[dict], limit: int = 3, repeats: int = 2) -> tuple[dict, list[str]]:
    """서버 판정 확인 — 원장 문장을 POST /v1/cs/chat 에 넣어 '승인 필요' 판정을 읽는다.

    지식 베이스를 고쳐도 서버가 승인 대기로 돌리면 1차 해결되지 않는다. 같은 문장을 두 번 넣어
    판정이 흔들리는지(모델 판단 의존)도 함께 본다. 결과는 진단 원인이 아니라 **참고 증거**로 쓴다.
    """
    seen, results, notes = set(), {}, []
    for rec in records:
        intent = classify(rec)
        if intent["id"] in seen or intent.get("requires_owner") or intent["id"] == "unclassified":
            continue
        if len(results) >= limit:
            break
        seen.add(intent["id"])
        attempts = []
        for _ in range(max(1, repeats)):
            payload = json.dumps(
                {"site": rec.get("site") or "aidodo", "lang": "ko", "agent_id": "manager", "message": redact(rec.get("summary"))},
                ensure_ascii=False,
            ).encode("utf-8")
            req = urllib.request.Request(
                f"{API_BASE}/v1/cs/chat", data=payload, headers={"content-type": "application/json"}, method="POST"
            )
            try:
                with urllib.request.urlopen(req, timeout=25) as res:
                    body = json.loads(res.read().decode("utf-8"))
                info = body.get("intent") or {}
                attempts.append(
                    {
                        "category": info.get("category"),
                        "needs_owner_approval": bool(info.get("needs_owner_approval")),
                        "approval_reason": info.get("approval_reason"),
                    }
                )
            except Exception as err:  # noqa: BLE001 — 프로브 실패는 치명적이지 않다
                notes.append(f"chat 프로브 실패({intent['id']}): {err}")
        if attempts:
            results[intent["id"]] = {
                "receipt_no": rec.get("receipt_no"),
                "attempts": attempts,
                "unstable": len({a["needs_owner_approval"] for a in attempts}) > 1,
            }
    return results, notes


def diagnosis(records: list[dict], kb: Knowledge, probes: dict | None = None) -> list[dict]:
    out = []
    for rec in records:
        intent = classify(rec)
        covered = kb.covers(intent) if intent["id"] != "unclassified" else False
        causes = []
        if intent.get("requires_owner"):
            causes.append("legitimate_approval")
        else:
            if intent["id"] == "unclassified":
                causes.append("unmapped_intent")
            elif not covered:
                causes.append("kb_gap")
            if rec.get("category_code") == "complaint" and intent["kind"] in ("quote", "info", "refund_procedure"):
                causes.append("category_mismatch")
            note = str(rec.get("owner_note") or "")
            genuine_exception = re.search(r"할인|특가|면제|감액|%|단가", str(rec.get("summary") or ""))
            if "예외 견적" in note and not genuine_exception:
                causes.append("rule_false_positive")
            # 서버 규칙(api.aidodo.kr)은 '견적 요청'이라는 말만 들어도 예외 견적으로 본다.
            if intent["kind"] == "quote" and re.search(r"견적\s*요청", str(rec.get("summary") or "")) and not genuine_exception:
                causes.append("rule_false_positive")
        fix_owner = []
        if "legitimate_approval" in causes:
            fix_owner.append("human")
        if {"kb_gap", "category_mismatch"} & set(causes):
            fix_owner.append("cs.aidodo.kr")
        if "rule_false_positive" in causes:
            fix_owner.append("b2b-aidodo-api")
        out.append(
            {
                "receipt_no": rec.get("receipt_no"),
                "id": rec.get("id"),
                "site": rec.get("site"),
                "category": rec.get("category"),
                "agent": rec.get("agent_id"),
                "status": rec.get("status"),
                "intent": intent["id"],
                "intent_label": intent["label"],
                "requires_owner": bool(intent.get("requires_owner")),
                "covered_before": covered,
                "causes": causes,
                "fix_owner": fix_owner,
                "summary": (str(rec.get("summary") or ""))[:180],
            }
        )
    return out


# ── 처방 ─────────────────────────────────────────────────────────────
def digits_in(text: str) -> set[str]:
    return set(re.findall(r"\d+(?:[.,]\d+)?", text))


def validate_entry(entry: dict, corpus: str) -> list[str]:
    """사실 훼손·보장 문구·중복 방지 검사. 문제 목록을 돌려준다(빈 목록이면 통과)."""
    problems = []
    q_ko = entry["question"]["ko"]
    a_ko = entry["answer"]["ko"]
    text = " ".join([q_ko, a_ko, entry["question"]["en"], entry["answer"]["en"]])
    for phrase in BANNED_PHRASES:
        if phrase in text:
            problems.append(f"금지 문구 포함: {phrase}")
    known = digits_in(corpus)
    for num in digits_in(text):
        if num not in known:
            problems.append(f"공개 문서에 없는 숫자: {num}")
    if not q_ko.strip().endswith("?"):
        problems.append("질문이 물음표로 끝나지 않음")
    if len(a_ko) < 40:
        problems.append("답변이 너무 짧음(사실 안내 불충분)")
    if not entry.get("evidence"):
        problems.append("근거(evidence) 없음")
    for ev in entry.get("evidence") or []:
        if not ev.get("source"):
            problems.append("근거에 출처 없음")
    return problems


def propose(kb: Knowledge, rows: list[dict]) -> tuple[list[dict], list[str]]:
    """패치 후보 — 진단에서 kb_gap 이 나온 의도만, 이미 등록·반영된 것은 뺀다."""
    wanted, notes = [], []
    gaps = {r["intent"] for r in rows if "kb_gap" in r["causes"] or "category_mismatch" in r["causes"]}
    for intent_id in sorted(gaps):
        intent = INTENT_BY_ID.get(intent_id)
        if not intent:
            notes.append(f"미분류 의도({intent_id}) — 처방 문안 없음, 사람 판단 필요")
            continue
        key = intent.get("playbook")
        if not key:
            notes.append(f"{intent['label']} — playbook 없음, 사람 판단 필요")
            continue
        if any(e.get("key") == key and kb.entry_live(e) for e in kb.entries()):
            continue
        body = PLAYBOOK[key]
        if body.get("claims_no_approval") and any(
            r["intent"] == intent_id and {"api_rule_gate", "rule_false_positive"} & set(r["causes"]) for r in rows
        ):
            notes.append(f"{key} — 서버 승인 규칙이 아직 이 문안과 반대(프로브: 승인 필요)라 공개 보류 · API 쪽 수정 후 자동 반영")
            continue
        entry = {
            "key": key,
            "intent_id": intent_id,
            "question": dict(body["question"]),
            "answer": dict(body["answer"]),
            "evidence": list(body["evidence"]),
        }
        problems = validate_entry(entry, kb.raw)
        if problems:
            notes.append(f"{key} — 검증 실패: " + "; ".join(problems))
            continue
        wanted.append(entry)
    return wanted, notes


# ── 패치(파일 적용, 전부 멱등) ────────────────────────────────────────
def faq_count(html: str) -> int:
    sec = html.index('<section id="faq"')
    end = html.index("</section>", sec)
    return len(re.findall(r"<h3>", html[sec:end]))


def patch_faq_html(html: str, entry: dict) -> tuple[str, bool]:
    q, a = entry["question"]["ko"], entry["answer"]["ko"]
    if f"<h3>{esc(q)}</h3>" in html:
        return html, False
    sec = html.index('<section id="faq"')
    anchor = "    </div>\n  </section>"
    end = html.index(anchor, sec)
    ins = f"      <h3>{esc(q)}</h3>\n      <p>{esc(a)}</p>\n"
    return html[:end] + ins + html[end:], True


def patch_faq_lead(html: str) -> tuple[str, bool]:
    count = faq_count(html)
    word = KO_NUM.get(count)
    m = FAQ_LEAD_RE.search(html)
    if not word or not m or m.group(2) == word:
        return html, False
    return html[: m.start()] + m.group(1) + word + m.group(3) + html[m.end():], True


def patch_jsonld(html: str, entry: dict) -> tuple[str, bool]:
    m = re.search(r'^\{"@context":"https://schema.org","@type":"FAQPage".*$', html, re.M)
    if not m:
        raise SystemExit("index.html 에서 FAQPage JSON-LD 를 찾지 못했습니다.")
    data = json.loads(m.group(0))
    items = data.setdefault("mainEntity", [])
    if any(item.get("name") == entry["question"]["ko"] for item in items):
        return html, False
    items.append(
        {
            "@type": "Question",
            "name": entry["question"]["ko"],
            "acceptedAnswer": {"@type": "Answer", "text": entry["answer"]["ko"]},
        }
    )
    line = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return html[: m.start()] + line + html[m.end():], True


def render_llms_section(number: int, entries: list[dict], date: str) -> str:
    lines = [
        f"## {number}. 자주 막히는 지점 — 1차 안내로 끝내는 답",
        "",
        f"상담에서 되풀이되는 질문 중 1차 안내만으로 끝낼 수 있는 것을 모았습니다. 아래 답은 공개 안내(각 사이트 `llms.txt`·공개 조건)만 인용하며, 금액·일정은 담당 확인 후 회신합니다. 기준일 {date}.",
        "",
    ]
    for entry in entries:
        lines.append(f"- **{entry['question']['ko']}** — {entry['answer']['ko']}")
        lines.append(f"  - EN: {entry['question']['en']} — {entry['answer']['en']}")
    lines.append("")
    return "\n".join(lines)


def patch_llms(text: str, entries: list[dict], date: str) -> tuple[str, bool]:
    before = text
    # 1) 기존 섹션 제거(재실행 시 중복 방지)
    out, skip = [], False
    for line in text.split("\n"):
        if OUR_SECTION_RE.match(line):
            skip = True
            continue
        if skip and (line.startswith("## ") or line.startswith("last-updated:")):
            skip = False
        if not skip:
            out.append(line)
    text = "\n".join(out)
    # 2) 새 섹션 삽입
    nums = [int(m.group(1)) for m in re.finditer(r"^## (\d+)\.", text, re.M)]
    number = (max(nums) + 1) if nums else 1
    block = render_llms_section(number, entries, date)
    m = re.search(r"^last-updated: .*$", text, re.M)
    if m:
        text = text[: m.start()] + block + "\n" + text[m.start():]
    else:
        text = text.rstrip("\n") + "\n\n" + block
    # 3) 날짜 갱신
    text = re.sub(r"^- 최종 갱신: \d{4}-\d{2}-\d{2}", f"- 최종 갱신: {date}", text, count=1, flags=re.M)
    text = re.sub(r"^last-updated: \d{4}-\d{2}-\d{2}", f"last-updated: {date}", text, flags=re.M)
    return text, text != before


def patch_intake_hint(html: str) -> tuple[str, bool]:
    if 'data-i18n="catHint"' in html:
        return html, False
    select = '<select id="inCat"></select>'
    if select not in html:
        raise SystemExit("index.html 에서 접수 분류 select 를 찾지 못했습니다.")
    hint = (
        select
        + '\n        <p class="muted" data-i18n="catHint" style="margin:6px 0 0;font-size:12px">'
        + esc(INTAKE_HINT["ko"])
        + "</p>"
    )
    html = html.replace(select, hint, 1)
    # 5개 언어 팩에 catHint 키 추가 — 파일에 나오는 순서가 ko · en · ja · vi · zh 다.
    order = ["ko", "en", "ja", "vi", "zh"]
    idx = 0
    out_lines = html.split("\n")
    for i, line in enumerate(out_lines):
        m = re.match(r'^(\s*)fCat:"([^"]*)",(.*)$', line)
        if not m or idx >= len(order):
            continue
        lang = order[idx]
        idx += 1
        out_lines[i] = f'{m.group(1)}fCat:"{m.group(2)}",catHint:{json.dumps(INTAKE_HINT[lang], ensure_ascii=False)},{m.group(3)}'
    if idx != len(order):
        raise SystemExit(f"index.html 언어 팩 수가 예상과 다릅니다({idx}개).")
    return "\n".join(out_lines), True


def patch_widget_faq(js: str) -> tuple[str, bool]:
    if 'data-faq="1"' in js:
        return js, False
    # 1) 5개 언어 팩에 faq 라벨 추가 — approvalBadge 앞에 넣는다(팩마다 한 번씩).
    order = ["ko", "en", "ja", "vi", "zh"]
    parts = js.split('approvalBadge:')
    if len(parts) != len(order) + 1:
        raise SystemExit(f"widget.js 언어 팩 수가 예상과 다릅니다({len(parts) - 1}개).")
    rebuilt = parts[0]
    for lang, part in zip(order, parts[1:]):
        rebuilt += f"faq: {json.dumps(WIDGET_FAQ_LABEL[lang], ensure_ascii=False)}, approvalBadge:" + part
    js = rebuilt
    # 2) 하단 링크 추가
    anchor = """'<button class="link" type="button" data-act="full2">' + t("full") + " ↗</button></div>\""""
    if anchor not in js:
        raise SystemExit("widget.js 하단 링크 앵커를 찾지 못했습니다.")
    add = """'<a class="link" data-faq="1" href="https://cs.aidodo.kr/#faq" target="_blank" rel="noopener">' + t("faq") + '</a>' + """
    js = js.replace(anchor, add + anchor, 1)
    return js, True


def apply_patches(root: Path, entries: list[dict], with_structure: bool, date: str, kb: Knowledge) -> list[dict]:
    changes = []

    def report(name, changed, detail=""):
        if changed:
            changes.append({"file": name, "detail": detail})

    index = root / "index.html"
    html = read(index)
    start_html = html
    if with_structure:
        html, ch = patch_intake_hint(html)
        report("index.html", ch, "접수 분류 힌트(5개국어)")
    for entry in entries:
        html, ch = patch_faq_html(html, entry)
        report("index.html", ch, f"FAQ 본문 + {entry['key']}")
        html, ch = patch_jsonld(html, entry)
        report("index.html", ch, f"JSON-LD FAQPage + {entry['key']}")
    html, ch = patch_faq_lead(html)
    report("index.html", ch, "FAQ 개수 문구 갱신")
    if html != start_html:
        write(index, html)

    all_entries = kb.entries() + entries
    for name in ("llms.txt", "llms-full.txt"):
        p = root / name
        if not p.exists():
            continue
        text = read(p)
        new, ch = patch_llms(text, all_entries, date)
        report(name, ch, f"§{len(all_entries)}문항 반영")
        if ch:
            write(p, new)

    if with_structure:
        w = root / "widget.js"
        if w.exists():
            js = read(w)
            new, ch = patch_widget_faq(js)
            report("widget.js", ch, "하단 '자주 묻는 질문' 링크(5개국어)")
            if ch:
                write(w, new)
    return changes


# ── 측정 ─────────────────────────────────────────────────────────────
def measure(rows: list[dict], proposed: list[dict], kb: Knowledge) -> dict:
    total = len(rows)
    legit = [r for r in rows if r["requires_owner"]]
    kb_fixable = [r for r in rows if {"kb_gap", "category_mismatch"} & set(r["causes"])]
    api_gate = [r for r in rows if "rule_false_positive" in r["causes"]]
    covered_before = [r for r in rows if r["covered_before"]]
    new_intents = {e["intent_id"] for e in proposed}
    covered_after = [r for r in rows if r["covered_before"] or r["intent"] in new_intents]
    free = lambda r: not r["requires_owner"] and "rule_false_positive" not in r["causes"]  # noqa: E731
    auto_before = [r for r in covered_before if free(r)]
    auto_after = [r for r in covered_after if free(r)]

    def pct(n, d):
        return round(n * 100.0 / d, 1) if d else 0.0

    by_intent = {}
    for r in rows:
        b = by_intent.setdefault(r["intent"], {"label": r["intent_label"], "count": 0, "requires_owner": r["requires_owner"], "covered_before": False, "causes": set()})
        b["count"] += 1
        b["covered_before"] = b["covered_before"] or r["covered_before"]
        b["causes"].update(r["causes"])
        b["patch"] = "예정" if r["intent"] in new_intents else ("등록됨" if r["covered_before"] else "-")
    for v in by_intent.values():
        v["causes"] = sorted(v["causes"])

    return {
        "escalations": total,
        "legitimate": len(legit),
        "avoidable": total - len(legit),
        "kb_fixable": len(kb_fixable),
        "api_gate": len(api_gate),
        "coverage_before_pct": pct(len(covered_before), total),
        "coverage_after_pct": pct(len(covered_after), total),
        "auto_resolvable_before_pct": pct(len(auto_before), total),
        "auto_resolvable_after_pct": pct(len(auto_after), total),
        "by_intent": by_intent,
    }


# ── 기록 ─────────────────────────────────────────────────────────────
LOG_HEADER = """# CS_IMPROVE_LOG — cs.aidodo.kr 에스컬레이션 감소 루프 측정 기록

- 루프: `scripts/cs_self_improve.py` — 수집(원장) → 진단(원인 분류) → 처방·패치(공개 지식) → 측정(커버리지)
- 원장: `GET https://api.aidodo.kr/v1/admin/cs/summary` · 지식 베이스: `index.html`(FAQ·JSON-LD) · `llms.txt` · `llms-full.txt` · `assets/cs-kb.json`
- 커버리지 = **공개 지식 베이스가 그 의도에 답을 갖고 있는가**. 실제 `auto_resolved` 전환은 서버 승인 규칙(`api.aidodo.kr`)에 달려 있어 `rule_false_positive` 로 따로 센다.
- `auto_resolvable_*` = 승인이 필요 없고 지식이 답을 갖고 있으며 서버 규칙 오탐이 없는 비율(=1차 해결 가능 추정).
"""


def render_log(run: dict) -> str:
    m = run["metrics"]
    lines = [f"## {run['at_label']} · {run['mode']}", ""]
    lines.append(f"- 수집: `{run['source']}` · 원장 {run['state']} · 에스컬레이션 {m['escalations']}건 "
                 f"(정당 승인 {m['legitimate']} · 회피 가능 {m['avoidable']} · 지식 보완 대상 {m['kb_fixable']} · 규칙 오탐 {m['api_gate']})")
    lines.append(f"- 원장 현황: 총 {run['ledger'].get('total')}건 · 상태 {run['ledger'].get('by_status')} · auto_resolved_rate {run['ledger'].get('auto_resolved_rate_pct')}%")
    if run["patches"]:
        keys = ", ".join(p["key"] for p in run["patches"])
        lines.append(f"- 처방: 패치 {len(run['patches'])}건 — {keys}")
    else:
        lines.append("- 처방: 새 패치 0건 (이미 반영되었거나 처방 문안이 없는 유형)")
    if run["changes"]:
        detail = " · ".join(f"{c['file']}({c['detail']})" for c in run["changes"])
        lines.append(f"- 적용: {detail}")
    lines.append(f"- 측정: 커버리지 {m['coverage_before_pct']}% → {m['coverage_after_pct']}% · "
                 f"1차 해결 가능(추정) {m['auto_resolvable_before_pct']}% → {m['auto_resolvable_after_pct']}%")
    if run.get("probes"):
        bits = []
        for intent_id, probe in run["probes"].items():
            seq = " ↔ ".join(f"{a.get('category')}/승인필요={a.get('needs_owner_approval')}" for a in probe.get("attempts", []))
            bits.append(f"{intent_id}: {seq}" + (" · 판정 불안정" if probe.get("unstable") else ""))
        lines.append("- 서버 재질의 프로브(POST /v1/cs/chat, 참고용): " + "; ".join(bits))
    lines.append("")
    lines.append("| 의도 | 건수 | 정당 승인 | 기준선 커버 | 원인 | 패치 |")
    lines.append("|---|---|---|---|---|---|")
    for intent_id, info in sorted(m["by_intent"].items(), key=lambda kv: -kv[1]["count"]):
        patch = info.get("patch", "-")
        if patch == "예정" and run["mode"] == "apply":
            patch = "적용"
        lines.append(f"| {info['label']} (`{intent_id}`) | {info['count']} | {'예' if info['requires_owner'] else '아니오'} | "
                     f"{'예' if info['covered_before'] else '아니오'} | {', '.join(info['causes'])} | {patch} |")
    if run["notes"]:
        lines.append("")
        for note in run["notes"]:
            lines.append(f"- 참고: {note}")
    lines.append("")
    return "\n".join(lines)


def append_log(root: Path, run: dict) -> Path:
    p = root / LOG_REL
    text = read(p) if p.exists() else LOG_HEADER + "\n"
    write(p, text.rstrip("\n") + "\n\n" + render_log(run))


def save_register(kb: Knowledge, entries: list[dict], run: dict) -> None:
    reg = kb.register
    existing = {e.get("key") for e in reg.get("entries") or []}
    for entry in entries:
        if entry["key"] in existing:
            continue
        reg["entries"].append({**entry, "added_at": run["at"], "added_by": "scripts/cs_self_improve.py", "status": "applied"})
    reg["updated_at"] = run["at"]
    reg.setdefault("runs", []).append(
        {
            "at": run["at"],
            "mode": run["mode"],
            "source": run["source"],
            "escalations": run["metrics"]["escalations"],
            "patches": [p["key"] for p in run["patches"]],
            "coverage_before_pct": run["metrics"]["coverage_before_pct"],
            "coverage_after_pct": run["metrics"]["coverage_after_pct"],
            "ledger": run["ledger"],
        }
    )
    reg["runs"] = reg["runs"][-50:]
    write(kb.root / KB_REL, json.dumps(reg, ensure_ascii=False, indent=1) + "\n")


# ── 검증(드리프트) ────────────────────────────────────────────────────
def verify(root: Path) -> int:
    kb = Knowledge(root)
    entries = kb.entries()
    if not entries:
        print("등록된 지식 항목이 없습니다 (assets/cs-kb.json).")
        return 0
    bad = 0
    for entry in entries:
        live = kb.entry_live(entry)
        q_live = (entry.get("question") or {}).get("ko", "") in read(root / "index.html")
        print(f"{'OK ' if live and q_live else 'DRIFT'} {entry['key']} · intent={entry['intent_id']} · index.html={q_live} · llms={live}")
        if not (live and q_live):
            bad += 1
    print(f"\n{len(entries) - bad}/{len(entries)} 항목이 공개 파일에 그대로 있습니다.")
    return 1 if bad else 0


# ── 자체 검증 ────────────────────────────────────────────────────────
MOCK_ROWS = [
    {
        "id": "mock-1", "receipt_no": "CS-MOCK-0001", "site": "b2b", "category": "기술지원", "category_code": "tech_support",
        "agent_id": "b2b", "status": "needs_owner_approval", "needs_owner_approval": True,
        "summary": "[MOCK] AIDODO B2B가 거래 대금을 보관해 주나요? 에스크로가 되나요? 대금을 맡길 수 있는지 궁금합니다.",
        "owner_note": None, "created_at": "2026-12-17T00:00:00+00:00",
    },
    {
        "id": "mock-2", "receipt_no": "CS-MOCK-0002", "site": "kamf", "category": "고객 민원", "category_code": "complaint",
        "agent_id": "kamf", "status": "needs_owner_approval", "needs_owner_approval": True,
        "summary": "[MOCK] KAMF에서 저희 매장이 검색에 안 나옵니다. 등록은 했는데 왜 검색이 안 되는지 궁금합니다.",
        "owner_note": None, "created_at": "2026-12-17T00:05:00+00:00",
    },
    {
        "id": "mock-3", "receipt_no": "CS-MOCK-0003", "site": "pay", "category": "고객 민원", "category_code": "complaint",
        "agent_id": "complaint", "status": "needs_owner_approval", "needs_owner_approval": True,
        "summary": "[MOCK] 결제한 건 환불은 어떻게 요청하나요? 절차가 궁금합니다.",
        "owner_note": None, "created_at": "2026-12-17T00:10:00+00:00",
    },
    {
        "id": "mock-4", "receipt_no": "CS-MOCK-0004", "site": "pay", "category": "고객 민원", "category_code": "complaint",
        "agent_id": "complaint", "status": "needs_owner_approval", "needs_owner_approval": True,
        "summary": "[MOCK] 이번 달 결제 건 환불해 주세요. 금액이 잘못 청구됐습니다.",
        "owner_note": None, "created_at": "2026-12-17T00:15:00+00:00",
    },
]

MOCK_SUMMARY = {
    "ok": True, "okState": "ok", "time": "2026-12-17T00:20:00Z", "window_days": 30, "via": "selftest",
    "cs": {
        "state": "ok", "total": 4, "today": 4, "last_7d": 4, "last_30d": 4,
        "by_status": {"auto_resolved": 0, "in_progress": 0, "needs_owner_approval": 4, "approved": 0, "done": 0},
        "by_site": [], "by_category": [], "by_agent": [],
        "auto_resolved_rate_pct": 0.0, "truncated": False,
        "pending_approval": MOCK_ROWS, "recent": MOCK_ROWS,
    },
}


def selftest() -> int:
    failures = []

    def check(name, ok, detail=""):
        print(f"{'PASS' if ok else 'FAIL'} {name}" + (f" — {detail}" if detail and not ok else ""))
        if not ok:
            failures.append(name)

    scratch = ROOT.parent / ".scratch"
    scratch.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="cs-selftest-", dir=str(scratch)))
    for name in SURFACES:
        shutil.copy2(ROOT / name, tmp / name)
    (tmp / "assets").mkdir(parents=True, exist_ok=True)
    print(f"임시 사본: {tmp}")

    kb0 = Knowledge(tmp)
    rows = diagnosis(escalated_records(MOCK_SUMMARY), kb0)
    check("모의 4건을 에스컬레이션으로 수집", len(rows) == 4, f"{len(rows)}건")
    intents = {r["receipt_no"]: r["intent"] for r in rows}
    check("B2B 비수탁 문의 → b2b_non_custody", intents.get("CS-MOCK-0001") == "b2b_non_custody", intents.get("CS-MOCK-0001"))
    check("KAMF 검색 제한 → kamf_search_limit", intents.get("CS-MOCK-0002") == "kamf_search_limit", intents.get("CS-MOCK-0002"))
    check("환불 절차 문의 → refund_procedure", intents.get("CS-MOCK-0003") == "refund_procedure", intents.get("CS-MOCK-0003"))
    check("환불 요청(확정) → refund_request · 정당 승인", intents.get("CS-MOCK-0004") == "refund_request" and rows[3]["requires_owner"] is True)

    m0 = measure(rows, [], kb0)
    check("기준선 커버리지 0%", m0["coverage_before_pct"] == 0.0, m0["coverage_before_pct"])
    check("정당 승인 1건 / 회피 가능 3건", m0["legitimate"] == 1 and m0["avoidable"] == 3, f"{m0['legitimate']}/{m0['avoidable']}")

    props, notes = propose(kb0, rows)
    m0 = measure(rows, props, kb0)  # 기준선은 그대로, '적용 후'는 예상치
    check("패치 후보 3건 생성", len(props) == 3, f"{len(props)}건 · {notes}")
    check("모든 후보가 사실 검증 통과", all(not validate_entry(p, kb0.raw) for p in props))

    bad = dict(props[0], answer={"ko": "이 서비스는 환불을 100% 보장합니다.", "en": props[0]["answer"]["en"]})
    check("보장 문구 패치는 거부", bool(validate_entry(bad, kb0.raw)))
    bad2 = dict(props[0], answer={"ko": props[0]["answer"]["ko"] + " 응답은 37초입니다.", "en": props[0]["answer"]["en"]})
    check("없는 숫자 패치는 거부", any("숫자" in p for p in validate_entry(bad2, kb0.raw)))

    date = "2026-12-17"
    changes = apply_patches(tmp, props, with_structure=True, date=date, kb=kb0)
    check("파일이 실제로 바뀜", bool(changes), str(changes))

    html = read(tmp / "index.html")
    check("FAQ 항목 8 → 11", faq_count(html) == 11, faq_count(html))
    check("FAQ 도입 문구 개수 갱신(열한)", "확인하는 열한 가지입니다" in html)
    m = re.search(r'^\{"@context":"https://schema.org","@type":"FAQPage".*$', html, re.M)
    ld = json.loads(m.group(0))
    check("JSON-LD 11문항", len(ld["mainEntity"]) == 11, len(ld["mainEntity"]))
    check("JSON-LD 중복 없음", len({i["name"] for i in ld["mainEntity"]}) == 11)
    check("접수 힌트 5개국어", html.count('catHint:"') == 5, html.count('catHint:"'))
    js = read(tmp / "widget.js")
    check("위젯 FAQ 라벨 5개국어", js.count('faq: "') == 5, js.count('faq: "'))
    check("위젯 하단 FAQ 링크", 'data-faq="1"' in js)
    llms = read(tmp / "llms.txt")
    check("llms.txt 보강 섹션", "자주 막히는 지점" in llms and "무인수납기" not in llms)
    check("llms.txt 날짜 갱신", f"last-updated: {date}" in llms)

    run = {
        "at": now_kst().isoformat(timespec="seconds"), "at_label": now_kst().strftime("%Y-%m-%d %H:%M KST"),
        "mode": "selftest", "source": "mock", "state": "ok", "ledger": MOCK_SUMMARY["cs"],
        "patches": props, "changes": changes, "metrics": m0, "notes": notes,
    }
    save_register(kb0, props, run)
    append_log(tmp, run)
    kb1 = Knowledge(tmp)
    check("등록부 3항목 반영", len(kb1.entries()) == 3, len(kb1.entries()))
    m_rows = diagnosis(escalated_records(MOCK_SUMMARY), kb1)
    m1 = measure(m_rows, [], kb1)
    check("적용 후 커버리지 75%", m1["coverage_after_pct"] == 75.0, m1["coverage_after_pct"])
    check("1차 해결 가능(추정) 0% → 75%", m1["auto_resolvable_before_pct"] == 75.0 and m1["auto_resolvable_after_pct"] == 75.0,
          f"{m1['auto_resolvable_before_pct']}→{m1['auto_resolvable_after_pct']}")
    check("정당 승인 건은 그대로 승인", [r for r in m_rows if r["receipt_no"] == "CS-MOCK-0004"][0]["causes"] == ["legitimate_approval"])

    props2, _ = propose(kb1, m_rows)
    check("재실행 시 새 패치 0건(멱등)", props2 == [], str([p["key"] for p in props2]))
    changes2 = apply_patches(tmp, props2, with_structure=True, date=date, kb=kb1)
    check("재적용 시 파일 변화 0", changes2 == [], str(changes2))

    log = read(tmp / LOG_REL)
    check("측정 로그 기록", "커버리지 0.0% → 75.0%" in log, log[-200:])

    print()
    if failures:
        print(f"실패 {len(failures)}건: {', '.join(failures)}")
        print(f"(임시 사본은 확인용으로 남겨 둡니다: {tmp})")
        return 1
    print("전부 통과 — 수집→진단→처방·패치→측정 루프가 모의 3종을 1차 해결 가능으로 전환했습니다.")
    shutil.rmtree(tmp, ignore_errors=True)
    return 0


# ── 실행 ─────────────────────────────────────────────────────────────
def run_loop(args) -> int:
    root = Path(args.root).resolve() if args.root else ROOT
    kb = Knowledge(root)
    summary, source = load_summary(args)
    cs = summary.get("cs") or {}
    if summary.get("okState") not in (None, "ok") or cs.get("state") not in (None, "ok"):
        print(f"원장 상태가 '{summary.get('okState') or cs.get('state')}' 입니다 — 집계를 신뢰할 수 없어 처방하지 않습니다.")
    records = escalated_records(summary)
    probes = {}
    probe_notes = []
    if args.probe_chat and records:
        probes, probe_notes = probe_chat(records)
    rows = diagnosis(records, kb, probes)
    proposed, notes = propose(kb, rows)
    notes = probe_notes + notes
    metrics = measure(rows, proposed, kb)
    at = now_kst()
    run = {
        "at": at.isoformat(timespec="seconds"),
        "at_label": at.strftime("%Y-%m-%d %H:%M KST"),
        "mode": "apply" if args.apply else "dry-run",
        "source": source,
        "state": cs.get("state") or summary.get("okState"),
        "ledger": {
            "total": cs.get("total"),
            "today": cs.get("today"),
            "by_status": cs.get("by_status"),
            "auto_resolved_rate_pct": cs.get("auto_resolved_rate_pct"),
        },
        "patches": proposed,
        "changes": [],
        "metrics": metrics,
        "notes": notes,
        "probes": probes,
        "diagnosis": rows,
    }

    if args.apply:
        run["changes"] = apply_patches(root, proposed, with_structure=not args.no_structure, date=at.strftime("%Y-%m-%d"), kb=kb)
        if proposed:
            save_register(kb, proposed, run)
        append_log(root, run)

    if args.json:
        print(json.dumps({k: v for k, v in run.items() if k != "diagnosis"} | {"diagnosis": rows}, ensure_ascii=False, indent=1))
        return 0

    print(f"수집  {source} · 원장 {run['state']} · 총 {cs.get('total')}건 · 에스컬레이션 {metrics['escalations']}건")
    print(f"      상태 {cs.get('by_status')} · auto_resolved_rate {cs.get('auto_resolved_rate_pct')}%")
    if rows:
        print("진단  (접수번호 · 의도 · 원인 · 고칠 곳)")
        for r in rows:
            print(f"      {r['receipt_no']} · {r['intent_label']} · {','.join(r['causes'])} · {','.join(r['fix_owner'])}")
    if proposed:
        print(f"처방  패치 {len(proposed)}건 — " + ", ".join(p["key"] for p in proposed))
    else:
        print("처방  새 패치 0건")
    for note in notes:
        print(f"      참고: {note}")
    print(f"측정  커버리지 {metrics['coverage_before_pct']}% → {metrics['coverage_after_pct']}% · "
          f"1차 해결 가능(추정) {metrics['auto_resolvable_before_pct']}% → {metrics['auto_resolvable_after_pct']}% · "
          f"정당 승인 {metrics['legitimate']} · 지식 보완 {metrics['kb_fixable']} · 서버 규칙 걸림 {metrics['api_gate']}")
    for intent_id, probe in (probes or {}).items():
        seq = " ↔ ".join(f"{a.get('category')}/승인필요={a.get('needs_owner_approval')}" for a in probe.get("attempts", []))
        print(f"프로브 {intent_id} · {seq}" + (" · 판정 불안정(모델 의존)" if probe.get("unstable") else ""))
    if args.apply:
        if run["changes"]:
            print("적용  " + " · ".join(f"{c['file']}({c['detail']})" for c in run["changes"]))
        else:
            print("적용  변경 없음")
        print(f"기록  {root / LOG_REL}")
    else:
        print("(미리보기 — 파일을 고치지 않았습니다. 적용하려면 --apply)")
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="cs.aidodo.kr CS 에스컬레이션 감소 루프")
    p.add_argument("--apply", action="store_true", help="패치 적용 + CS_IMPROVE_LOG.md 기록 (기본은 미리보기)")
    p.add_argument("--no-structure", action="store_true", help="구조 패치(접수 힌트·위젯 FAQ 링크) 제외")
    p.add_argument("--input", help="저장된 /v1/admin/cs/summary JSON 경로")
    p.add_argument("--days", type=int, default=90, help="집계 기간(기본 90일)")
    p.add_argument("--admin-key", help="어드민 키(기본 PLATFORM_ADMIN_KEY 환경변수)")
    p.add_argument("--json", action="store_true", help="결과를 JSON으로 출력")
    p.add_argument("--probe-chat", action="store_true", help="원장 문장을 POST /v1/cs/chat 에 넣어 서버 승인 규칙을 확인(개인정보 가림)")
    p.add_argument("--verify", action="store_true", help="등록 지식이 공개 파일에 남아 있는지 확인")
    p.add_argument("--selftest", action="store_true", help="모의 케이스로 루프 실측 검증")
    p.add_argument("--root", help="사이트 루트(기본 work/cs-aidodo)")
    args = p.parse_args(argv)

    if args.selftest:
        return selftest()
    if args.verify:
        return verify(Path(args.root).resolve() if args.root else ROOT)
    return run_loop(args)


if __name__ == "__main__":
    sys.exit(main())
