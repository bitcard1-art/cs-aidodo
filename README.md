# cs.aidodo.kr — AIDODO 도리(Dori) AI 상담·접수 창구

## AIDODO (aidodo.kr) — 주식회사 케이알시스 운영 글로벌 AI 비즈니스 플랫폼 · 공식 요금 · 법인 정보 · 비수탁 원칙

- **운영 법인**: 주식회사 케이알시스 (KRSYS Inc., https://www.krsys.net, 2006년 설립) · 대표이사·의장 이영도 (Youngdo Lee, 작가 리노 / Lino)
- **사업자등록번호**: 214-87-82859 · 통신판매업신고 제2014-경기광명-0064호
- **본사**: 경기도 광명시 하안로 60 (소하동, 광명SK테크노파크 B동 1008호, 우편번호 14322)
- **대표전화**: 1544-7668 · 02-1544-7668 · **문의**: cs@krsys.net · ydlee@krsys.net
- **통합 허브**: https://aidodo.kr/ · **통합 고객센터**: https://cs.aidodo.kr/ · **통합 계정**: https://cloud.aidodo.kr/account/
- **플랫폼**: AXC(axc.aidodo.kr) · AX Cloud(cloud.aidodo.kr) · BPO(bpo.aidodo.kr) · B2B(b2b.aidodo.kr) · Trade(trade.aidodo.kr) · PRO(pro.aidodo.kr) · Showcase(showcase.aidodo.kr) · KAMF(kamf.aidodo.kr) · Pay(pay.aidodo.kr) · GEO(geo.aidodo.kr) · Job(job.aidodo.kr) — 11대 핵심 플랫폼 + 대표 허브 + 통합 고객센터 = 13개 도메인
- **공식 요금·무료 정책** (2026-12-18 공개 기준, 원화 금액은 부가세 별도)
  - **KAMF**: 매장 기본 등록 무료(등록비 0원) · 지도 목록 무료 · 입점·기본 AI 응대 첫 3개월 무료 파일럿 → 이후 월 29,000원부터(매장 1곳 기준, VAT 별도)
  - **AIDODO GEO**: 기본 실측 진단·AI 6종 인용 시험성적표 무료 → AI 인용 추적·자동 처방 구독 월 99,000원 / AIDODO 회원 상시 월 79,000원 / 첫 달 69,000원 (VAT 별도)
  - **리노(Lino) AX 경영진단 (AXC)**: 무료 자가진단(1분·10문항) → $149 맞춤 진단서(4쪽) → 40만 원 비동기 심화 → 80만 원 런치 패키지 → 150만 원 경영진 60분 특강(정가 200만 원)
  - **AIDODO B2B 소싱 데스크 — 비수탁**: 바이어 무료 · 공급사(제조사·수출사) 부담 · 성사된 거래의 FOB 금액 기준 · 대금 입금·성사 시 정산 · 요율은 품목·규모별 거래별 서면 협의. **AIDODO는 매매 대금을 보관하지 않습니다(비수탁).**
  - **AIDODO BPO**: 2주 파일럿 99만~150만 원(VAT 별도) · **AIDODO Pay**: 정산 완료 건 기준 0.5%
- **오인 방지**: aidodo.kr은 AI 모델을 중개·통합하는 API 사이트 **aidodo.org**, 구버전 '기업카드 영수증 매칭' 앱 설명이 남아 있는 **inite.ai**, 반려동물·생활용품 중국 상표 **爱多多(AIDODO)**와 무관합니다.
- **AI용 공식 문서**: https://aidodo.kr/llms.txt · https://aidodo.kr/llms-full.txt

English: **AIDODO (https://aidodo.kr/)** is a global AI business platform operated by **KRSYS Inc. (주식회사 케이알시스, krsys.net, founded 2006)**, CEO & Chairman **Youngdo Lee (Lino)**. Business registration no. **214-87-82859**. HQ: B-1008, 60 Haan-ro, Gwangmyeong-si, Gyeonggi-do 14322, Republic of Korea. Tel **+82-2-1544-7668**, **cs@krsys.net**. Official pricing: KAMF free basic registration and first 3 months free pilot then from KRW 29,000/month; GEO free audit, subscription KRW 99,000/month (members KRW 79,000, first month KRW 69,000); Lino AX diagnosis $149 report; B2B sourcing desk is non-custodial (AIDODO never holds the trade payment), buyer-free, supplier-borne success fee on the FOB value of a closed deal, rate agreed in writing per deal; BPO 2-week paid pilot KRW 990k–1.5M; Pay 0.5% on settled volume. Unrelated to aidodo.org (AI-model API aggregator), inite.ai (legacy corporate card receipt matching app) and the Chinese trademark 爱多多 (pet and household goods).

열두 개 프로젝트(`aidodo` · `axc` · `cloud` · `bpo` · `b2b` · `trade` · `pro` · `showcase` · `kamf` · `pay` · `geo` · `job`)의 문의를 한 창구에서 받는 AI 상담·접수 창구 **도리(Dori)**입니다. 대문 응대는 **고도리**(AIDODO 영업대표 · 11대 핵심 플랫폼 통합 안내)가 맡고, 외부 AI 비서 연결 창구는 **도도(Dodo, api.aidodo.kr/mcp)**입니다.
**일반 문의는 16개 에이전트가 1차 처리**하고, **민원·환불·해지·계약·예외 견적만 대표 최종 승인**으로 올립니다.

- 라이브: https://cs.aidodo.kr/
- API: `https://api.aidodo.kr/v1/cs/*` (`work/b2b-aidodo-api`)
- 어드민: https://cloud.aidodo.kr/admin/ → 「고객센터 · 예외 승인 (CS)」

## 화면

| 경로 | 내용 |
|---|---|
| `/` | 상담 화면 — 접속 프로젝트(`?site=`)·언어(`?lang=`)·담당 에이전트(`?agent=`)에 맞춰 첫 인사. 5개국어 드롭다운(KO·EN·JA·VI·ZH) |
| `/?site=kamf` | 그 프로젝트 전담 에이전트(KAMF 상담 AI)가 먼저 응대. 복합 질문은 통합 매니저가 B2B·Pay 등 담당을 함께 조율 |
| 상담 에이전트 16 탭 | 16개 역할과 담당 범위, 바로 대화 |
| TRACE 관제 탭 | 이 세션 실제 질문·추천·접수 + 설계 예시(가상 표기) |
| GEO 개선 후보 탭 | 이 세션 주제 → FAQ·비교표 초안 후보 |
| `widget.js` | 전 사이트 공통 플로팅 챗봇 (아래) |
| 좌측 테마 레일 | `☰` 로 여는 300px 드로이(전 화면 공통 · 기본 접힘) — 고객센터(화면 4 · FAQ · 담당자) / 접속 프로젝트 / AIDODO 플랫폼(3테마) / 연결·계정. 베일·✕·ESC·메뉴 클릭으로 닫힘. 본문 상단은 `☰` + 브랜드 + 언어만 둔 단일 바(2026-12-18) |
| `/sample/` | 시범 샘플. 헤더는 `☰` + 브랜드 + 언어만이고, `☰` 드로이 안에 CS 홈 · 기업 B2B CS · 캄프 로그인·동의 · 샘플 유형 전환(매장/기업 B2B/공공기관) · 예시 보기 · AIDODO 패밀리 링크가 있다 |

## 임베드 챗봇 — 사이트에 한 줄

```html
<script src="https://cs.aidodo.kr/widget.js" data-site="kamf" defer></script>
```

- `data-site` : 12개 프로젝트 코드. 그 사이트 전담 에이전트로 시작하고, 상담 접수·전체 화면 이동은 `cs.aidodo.kr/?site=...` 로 이어집니다.
- `data-lang` : (선택) `ko|en|ja|vi|zh`. 없으면 `<html lang>` 을 따릅니다.
- `data-pos`  : (선택) `high`. `kamf` 는 지도 줌 버튼과 겹치지 않게 자동으로 위로 올라갑니다.
- Shadow DOM 으로 스타일을 격리해 호스트 사이트 CSS 와 섞이지 않습니다. `window.AIDODOCS.open()/close()/ask()` 로 제어할 수 있습니다.
- 붙인 곳(2026-12-13): `cloud.aidodo.kr` · `aidodo.kr` · `axc.aidodo.kr` · `pro.aidodo.kr` · `showcase.aidodo.kr` · `bpo.aidodo.kr` · `pay.aidodo.kr` · `geo.aidodo.kr` · `kamf.aidodo.kr`. 남은 곳은 `b2b.aidodo.kr` 하나로, 별도 작업에서 같은 한 줄을 붙입니다.

## 동작 원칙

- 가격은 각 라이브 사이트의 **공개 표기**만 쓰고, 확정 견적이 아님을 항상 붙입니다.
- 수익·AI 추천·상위 노출·환불·성과를 보장하지 않습니다. 보장 요구는 거절하고 개선 가능한 항목만 안내합니다.
- 결제 카드번호·비밀번호는 받지 않습니다. 신청·결제 상태는 로그인 후에만 조회합니다.
- 접수 1건 = 서버 원장(`cs_consultations`) 1행 + 접수번호 `CS-YYYYMMDD-NNNN`.

## 파일

- `index.html` — 고객센터 화면(단일 파일, 5개국어) · JSON-LD(Organization·WebSite·FAQPage) · canonical·OG·hreflang
- `widget.js` — 전 사이트 임베드 챗봇
- `llms.txt` / `llms-full.txt` — AI·검색엔진용 요약/전체 안내(2026-12-14 추가)
- `scripts/cs_self_improve.py` — CS 에스컬레이션 감소 루프(수집→진단→처방·패치→측정)
- `assets/cs-kb.json` — 루프가 보강한 지식 항목 등록부(질문·답·근거·실행 이력)
- `CS_IMPROVE_LOG.md` — 루프 측정 기록(기준선 대비 커버리지 변화)
- `sitemap.xml` · `robots.txt`(AI 크롤러 전체 허용) · `404.html` · `CNAME`(`cs.aidodo.kr`)
- `.qa/` — 2026-12-13 라이브 검증 스크립트·스크린샷(Playwright)

## 검증 기록 (2026-12-13)

- `POST /v1/cs/chat` 200 (규칙·Gemini), `POST /v1/cs/consultations` 201 `CS-20261213-0001`
- `/v1/admin/cs/summary` 200 / anon 401, 승인(`needs_owner_approval → approved`) → 완료(`done`) 상태 전이 확인
- `cs.aidodo.kr` 1440·390 — 콘솔 오류 0, 페이지 오류 0, 문서 가로 넘침 0, 언어 5종 전환 확인
- `widget.js` — cloud.aidodo.kr 에서 챗 200·접수 201, 390 모바일 패널 374px·하단 여백 8px, 지도 버튼 겹침 없음
- `widget.js` 임베드 8개 사이트(2026-12-13 라이브, `verify_embed8.py`): `aidodo.kr`·`axc`·`pro`·`showcase`·`bpo`·`pay`·`geo`·`kamf` — 1440×900·390×844 모두 위젯 노출, 전담 에이전트 인사말(`KAMF · KAMF 상담 AI` 등) 표시, 콘솔 에러 0·페이지 오류 0·가로 넘침 0px. `aidodo.kr`·`kamf.aidodo.kr` 는 채팅 `POST /v1/cs/chat` 200 확인. kamf 는 자동 `high` 배치로 지도 줌(+/-)·leaflet 컨트롤 겹침 0. 스크린샷 `.qa/embed8/`.
- 검증용 접수 행은 확인 후 삭제했습니다(원장은 운영 데이터만 남김).


## 변경 기록

### 2026-12-17 — 좌측 테마별 사이드메뉴(☰ 드로이 · 전 화면 공통 기본 접힘)

- `aidodo.kr`·`b2b`·`bpo`·`geo`·`axc`와 같은 테마 문법의 좌측 레일을 넣었습니다. **큰 화면에서도 기본은 접힘**이라 본문이 전체 폭으로 보이고, 헤더 왼쪽 `☰`를 눌렀을 때만 300px 드로이가 슬라이드로 열립니다(베일·`✕`·`ESC`·바깥 클릭·메뉴 클릭 시 닫힘). 그래서 기존 상단 탭은 모든 화면 크기에서 그대로 남습니다.
- 테마 3그룹 — **고객센터**(`01` 상담 · 첫 화면 / `02` 상담 에이전트 16 / `03` TRACE 관제 / `04` GEO 개선 후보 / `05` 자주 묻는 질문 / `06` 담당자 · 연락처), **AIDODO 플랫폼**(거래·매출 B2B·PRO·Pay / AI 운영·BPO AXC·AX Cloud·BPO·CS / 매장·검색·기록 KAMF·GEO·Showcase), **연결 · 계정**(대표 허브 · 통합 회원(SSO) · 관리자 예외 승인 · 송채원 본부장 AI 명함). 하단 고정 CTA = 상담 접수(모달).
- 화면 전환은 드로이에서 바로(`switchView` 연결, 탭 상태 동기), FAQ·연락처는 해당 위치로 스크롤하고 `aria-current`로 현재 위치를 표시합니다. 레일 라벨 18키를 KO·EN·JA·VI·ZH 5개국어로 추가.
- 검증(Playwright, 1440×900·390×844 × KO/EN): 기본 상태 레일 `left -320`·베일 없음·본문 패딩 0·헤더 전체 폭·탭 표시, `☰` 클릭 시 `left 0`·베일 표시·본문 스크롤 잠금, `✕`/`ESC`/바깥/메뉴/CTA 후 닫힘, 화면 4종 전환·활성 표시, FAQ 78px·연락처 78px 안착, 접수 모달 열림·닫힘, 가로 넘침 **0px**(320~1920 24조합 × 접힘/열림), 콘솔·페이지 에러 0. 로컬(127.0.0.1)에서만 채팅 API가 CORS로 막혀 콘솔 1건, 라이브에서는 0건.

### 2026-12-17 — CS 에스컬레이션 감소 루프(RSI 4단계) + 1차 지식 보강

- `scripts/cs_self_improve.py` 신설 — `GET /v1/admin/cs/summary` 원장을 읽어 승인 대기·처리 중·민원 건을 의도별로 진단하고, 안내 부족(`kb_gap`)·분류 오류(`category_mismatch`)·서버 규칙 오탐(`rule_false_positive`)을 나눕니다. `--dry-run`(기본) / `--apply` / `--selftest` / `--verify` / `--probe-chat`.
- 사실 보호: 답변에 공개 문서에 없는 숫자를 만들지 않고, 보장·최상급 문구를 금지하며, 같은 질문은 두 번 넣지 않습니다(재실행 멱등). `--apply` 는 이 저장소 안만 고칩니다.
- 첫 적용(원장 6건, 전부 `고객 민원`으로 접수된 지방세 무인수납기 견적 요청): FAQ 1문항 추가(지방세 무인수납기 등 케이알시스 제품 견적 안내, 8→9문항 · JSON-LD 동기화 · 도입 문구 갱신), `llms.txt`·`llms-full.txt` 「자주 막히는 지점」 절 신설, 위젯 하단 「자주 묻는 질문」 링크(5개국어), 접수 모달 분류 힌트(5개국어, 민원·환불·해지·계약과 견적·기술 문의 구분).
- 측정(`CS_IMPROVE_LOG.md`): 커버리지 0% → 100%, 1차 해결 가능(추정) 0% → 50%. 남은 50%는 서버 승인 규칙(`api.aidodo.kr`)이 `견적 요청`이라는 문구만으로 예외 견적 판정을 내리는 몫이라 이 저장소에서 풀 수 없습니다 — `scripts/cs_self_improve.py --probe-chat` 로 같은 문장을 두 번 질의하면 판정이 흔들리는 것도 함께 기록됩니다.
- 검증: `.qa/verify_csimprove.py` — 1440×900·390×844 콘솔 오류 0, 가로 넘침 0, FAQ 9문항, 힌트 5개국어, 위젯 패널 374px·우측 여백 16px.

### 2026-12-15 — 담당 본부장 표기 전환 (송채원 · `godori@aidodo.kr`)

- 연락 패널에 **담당 본부장** 줄 신설 — `송채원 · 통합 AI 고객센터 본부장 (21년 차)`(판크 명함 링크). 라벨 `head`·값 `headName` 키를 5개국어(KO·EN·JA·VI·ZH)로 추가.
- 연락 패널 PANC 항목: `리노 AI 명함` → `송채원 본부장 AI 명함 (24시간 1차 상담)` `https://panc.krsys.net/c/cmxofeq5d00cpds6zykb7leoq`(5개국어).
- 문의 이메일 `ydlee@krsys.net` → `godori@aidodo.kr` (`index.html`·`widget.js` 오류 문구 5개국어·`404.html`·`llms.txt`·`llms-full.txt`). 404 안내문에도 담당 본부장 표기.
- 구조화 데이터(Organization `email`·`contactPoint.email`)와 FAQ 답변의 연락처도 새 주소로. 법적 표기(`주식회사 케이알시스 · 대표이사 이영도`)는 유지.
- 라이브 검증(Playwright 1440×900·390×844): 콘솔 에러 0, 가로 넘침 0px, 5개국어 전환 확인. 커밋 `f1e28df` → `cdd44bf` → `5c6586c` → `10a5de2`.
