# cs.aidodo.kr — AIDODO 도리(Dori) AI 상담·접수 창구

열 개 프로젝트(`aidodo` · `axc` · `cloud` · `bpo` · `b2b` · `pro` · `showcase` · `kamf` · `pay` · `geo`)의 문의를 한 창구에서 받는 AI 상담·접수 창구 **도리(Dori)**입니다. 대문 응대는 **고도리**(AIDODO 영업대표 · 10대 플랫폼 통합 안내)가 맡고, 외부 AI 비서 연결 창구는 **도도(Dodo, api.aidodo.kr/mcp)**입니다.
**일반 문의는 14개 에이전트가 1차 처리**하고, **민원·환불·해지·계약·예외 견적만 대표 최종 승인**으로 올립니다.

- 라이브: https://cs.aidodo.kr/
- API: `https://api.aidodo.kr/v1/cs/*` (`work/b2b-aidodo-api`)
- 어드민: https://cloud.aidodo.kr/admin/ → 「고객센터 · 예외 승인 (CS)」

## 화면

| 경로 | 내용 |
|---|---|
| `/` | 상담 화면 — 접속 프로젝트(`?site=`)·언어(`?lang=`)·담당 에이전트(`?agent=`)에 맞춰 첫 인사. 5개국어 드롭다운(KO·EN·JA·VI·ZH) |
| `/?site=kamf` | 그 프로젝트 전담 에이전트(KAMF 상담 AI)가 먼저 응대. 복합 질문은 통합 매니저가 B2B·Pay 등 담당을 함께 조율 |
| 상담 에이전트 14 탭 | 14개 역할과 담당 범위, 바로 대화 |
| TRACE 관제 탭 | 이 세션 실제 질문·추천·접수 + 설계 예시(가상 표기) |
| GEO 개선 후보 탭 | 이 세션 주제 → FAQ·비교표 초안 후보 |
| `widget.js` | 전 사이트 공통 플로팅 챗봇 (아래) |

## 임베드 챗봇 — 사이트에 한 줄

```html
<script src="https://cs.aidodo.kr/widget.js" data-site="kamf" defer></script>
```

- `data-site` : 10개 프로젝트 코드. 그 사이트 전담 에이전트로 시작하고, 상담 접수·전체 화면 이동은 `cs.aidodo.kr/?site=...` 로 이어집니다.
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

### 2026-12-15 — 담당 본부장 표기 전환 (송채원 · `godori@aidodo.kr`)

- 연락 패널에 **담당 본부장** 줄 신설 — `송채원 · 통합 AI 고객센터 본부장 (21년 차)`(판크 명함 링크). 라벨 `head`·값 `headName` 키를 5개국어(KO·EN·JA·VI·ZH)로 추가.
- 연락 패널 PANC 항목: `리노 AI 명함` → `송채원 본부장 AI 명함 (24시간 1차 상담)` `https://panc.krsys.net/c/cmxofeq5d00cpds6zykb7leoq`(5개국어).
- 문의 이메일 `ydlee@krsys.net` → `godori@aidodo.kr` (`index.html`·`widget.js` 오류 문구 5개국어·`404.html`·`llms.txt`·`llms-full.txt`). 404 안내문에도 담당 본부장 표기.
- 구조화 데이터(Organization `email`·`contactPoint.email`)와 FAQ 답변의 연락처도 새 주소로. 법적 표기(`주식회사 케이알시스 · 대표이사 이영도`)는 유지.
- 라이브 검증(Playwright 1440×900·390×844): 콘솔 에러 0, 가로 넘침 0px, 5개국어 전환 확인. 커밋 `f1e28df` → `cdd44bf` → `5c6586c` → `10a5de2`.
