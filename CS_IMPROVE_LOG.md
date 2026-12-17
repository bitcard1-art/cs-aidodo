# CS_IMPROVE_LOG — cs.aidodo.kr 에스컬레이션 감소 루프 측정 기록

- 루프: `scripts/cs_self_improve.py` — 수집(원장) → 진단(원인 분류) → 처방·패치(공개 지식) → 측정(커버리지)
- 원장: `GET https://api.aidodo.kr/v1/admin/cs/summary` · 지식 베이스: `index.html`(FAQ·JSON-LD) · `llms.txt` · `llms-full.txt` · `assets/cs-kb.json`
- 커버리지 = **공개 지식 베이스가 그 의도에 답을 갖고 있는가**. 실제 `auto_resolved` 전환은 서버 승인 규칙(`api.aidodo.kr`)에 달려 있어 `rule_false_positive` 로 따로 센다.
- `auto_resolvable_*` = 승인이 필요 없고 지식이 답을 갖고 있으며 서버 규칙 오탐이 없는 비율(=1차 해결 가능 추정).

## 2026-12-17 19:13 KST · apply

- 수집: `https://api.aidodo.kr/v1/admin/cs/summary?days=90` · 원장 ok · 에스컬레이션 6건 (정당 승인 0 · 회피 가능 6 · 지식 보완 대상 6 · 규칙 오탐 3)
- 원장 현황: 총 6건 · 상태 {'auto_resolved': 0, 'in_progress': 4, 'needs_owner_approval': 2, 'approved': 0, 'done': 0} · auto_resolved_rate 0%
- 처방: 패치 1건 — krsys-offline-quote
- 적용: index.html(접수 분류 힌트(5개국어)) · index.html(FAQ 본문 + krsys-offline-quote) · index.html(JSON-LD FAQPage + krsys-offline-quote) · index.html(FAQ 개수 문구 갱신) · llms.txt(§1문항 반영) · llms-full.txt(§1문항 반영) · widget.js(하단 '자주 묻는 질문' 링크(5개국어))
- 측정: 커버리지 0.0% → 100.0% · 1차 해결 가능(추정) 0.0% → 50.0%
- 서버 재질의 프로브(POST /v1/cs/chat, 참고용): quote_krsys_offline: 견적 요청 (영업기회)/승인필요=True ↔ 견적 요청 (영업기회)/승인필요=True

| 의도 | 건수 | 정당 승인 | 기준선 커버 | 원인 | 패치 |
|---|---|---|---|---|---|
| 케이알시스 오프라인 제품(지방세 무인수납기 등) 견적·납품 (`quote_krsys_offline`) | 6 | 아니오 | 아니오 | category_mismatch, kb_gap, rule_false_positive | 적용 |
