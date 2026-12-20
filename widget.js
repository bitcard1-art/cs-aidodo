/* AIDODO AI 고객센터 — 전 사이트 공통 임베드 챗봇 위젯 (cs.aidodo.kr/widget.js)
 *
 * 사용: 어느 사이트 HTML 에든 아래 한 줄.
 *   <script src="https://cs.aidodo.kr/widget.js" data-site="kamf" defer></script>
 *
 * - data-site : 12개 프로젝트 코드(aidodo·axc·cloud·bpo·b2b·trade·pro·showcase·kamf·pay·geo·job). 그 사이트 전담 에이전트로 시작.
 * - data-lang : (선택) ko|en|ja|vi|zh. 없으면 <html lang> 을 따른다.
 * - data-pos  : (선택) kamf 처럼 지도 버튼과 겹치는 사이트는 자동으로 위로 올린다(직접 지정도 가능).
 *
 * 동작: 우측 하단 버튼 → 작은 팝업 채팅(실서버 POST https://api.aidodo.kr/v1/cs/chat) → 상담 접수(접수번호) → 전체 화면 이동.
 * 원칙: 가격은 서버가 각 사이트 공개 표기로만 붙인다. 보장·수익·노출은 약속하지 않는다.
 * 스타일은 Shadow DOM 으로 격리해 호스트 사이트 CSS 와 섞이지 않는다.
 */
(function () {
  "use strict";
  if (window.__AIDODO_CS_WIDGET__) return;
  window.__AIDODO_CS_WIDGET__ = true;

  var script = document.currentScript || (function () {
    var all = document.getElementsByTagName("script");
    for (var i = all.length - 1; i >= 0; i--) { if (/widget\.js/.test(all[i].src || "")) return all[i]; }
    return null;
  })();
  var API = "https://api.aidodo.kr";
  var SITE_PAGE = "https://cs.aidodo.kr/";
  var SITE = ((script && script.getAttribute("data-site")) || "aidodo").toLowerCase();
  var SITES = ["aidodo", "axc", "cloud", "bpo", "b2b", "trade", "pro", "showcase", "kamf", "pay", "geo", "job"];
  if (SITES.indexOf(SITE) < 0) SITE = "aidodo";
  var HTML_LANG = (document.documentElement.getAttribute("lang") || "ko").slice(0, 2).toLowerCase();
  var LANG = ((script && script.getAttribute("data-lang")) || HTML_LANG || "ko").toLowerCase();
  if (["ko", "en", "ja", "vi", "zh"].indexOf(LANG) < 0) LANG = "ko";
  var OFFSET = (script && script.getAttribute("data-pos")) || (SITE === "kamf" ? "high" : "");
  /* 모바일(≤600px)에서 플로팅 버튼을 띄우지 않고, 페이지 본문 안의 「AI 상담」 버튼으로 연다 —
     본문을 가리지 않게 하려는 사이트가 data-mobile-fab="hide" 로 요청한다. */
  var HIDE_MOBILE_FAB = (script && script.getAttribute("data-mobile-fab")) === "hide";

  var SITE_LABEL = {
    aidodo: "aidodo.kr", axc: "AXC", cloud: "AX Cloud", bpo: "AI BPO", b2b: "B2B",
    pro: "PRO", showcase: "Showcase", kamf: "KAMF", pay: "Pay", geo: "GEO",
    trade: "Trade", job: "Job"
  };
  var AGENT = {
    manager: { num: "01", ko: "고도리", en: "GoDori", ja: "ゴドリ", vi: "GoDori", zh: "高多莉(GoDori)" },
    member: { num: "02", ko: "회원관리 AI", en: "Account AI", ja: "会員管理AI", vi: "AI tài khoản", zh: "会员管理 AI" },
    axc: { num: "03", ko: "AXC 상담 AI", en: "AXC AI", ja: "AXC相談AI", vi: "AI AXC", zh: "AXC 咨询 AI" },
    cloud: { num: "04", ko: "Cloud 상담 AI", en: "Cloud AI", ja: "Cloud相談AI", vi: "AI Cloud", zh: "Cloud 咨询 AI" },
    bpo: { num: "05", ko: "BPO 상담 AI", en: "BPO AI", ja: "BPO相談AI", vi: "AI BPO", zh: "BPO 咨询 AI" },
    b2b: { num: "06", ko: "B2B 상담 AI", en: "B2B AI", ja: "B2B相談AI", vi: "AI B2B", zh: "B2B 咨询 AI" },
    pro: { num: "08", ko: "PRO 상담 AI", en: "PRO AI", ja: "PRO相談AI", vi: "AI PRO", zh: "PRO 咨询 AI" },
    showcase: { num: "09", ko: "Showcase 상담 AI", en: "Showcase AI", ja: "Showcase相談AI", vi: "AI Showcase", zh: "Showcase 咨询 AI" },
    kamf: { num: "10", ko: "KAMF 상담 AI", en: "KAMF AI", ja: "KAMF相談AI", vi: "AI KAMF", zh: "KAMF 咨询 AI" },
    pay: { num: "11", ko: "Pay 상담 AI", en: "Pay AI", ja: "Pay相談AI", vi: "AI Pay", zh: "Pay 咨询 AI" },
    geo: { num: "12", ko: "GEO 상담 AI", en: "GEO AI", ja: "GEO相談AI", vi: "AI GEO", zh: "GEO 咨询 AI" },
    trade: { num: "07", ko: "Trade 상담 AI", en: "Trade AI", ja: "Trade相談AI", vi: "AI Trade", zh: "Trade 咨询 AI" },
    job: { num: "13", ko: "Job 상담 AI", en: "Job AI", ja: "Job相談AI", vi: "AI Job", zh: "Job 咨询 AI" },
    complaint: { num: "14", ko: "불만·민원 처리 AI", en: "Complaint AI", ja: "苦情対応AI", vi: "AI khiếu nại", zh: "投诉处理 AI" },
    global: { num: "15", ko: "글로벌 통역 AI", en: "Global AI", ja: "通訳AI", vi: "AI phiên dịch", zh: "翻译 AI" },
    quality: { num: "16", ko: "상담 품질관리 AI", en: "Quality AI", ja: "品質管理AI", vi: "AI chất lượng", zh: "质量管理 AI" }
  };
  var T = {
    ko: { open: "AI 상담", title: "도리(Dori)", sub: "{site} · {agent}", ph: "궁금한 점을 적어 주세요", send: "보내기",
      talk: "상담 접수", full: "전체 화면", close: "닫기", minim: "접기",
      q1: "무엇을 도와주시나요?", q2: "가격이 궁금해요", q3: "담당자와 상담하고 싶어요",
      intakeTitle: "상담 접수", name: "이름 / 회사명", contact: "연락처 (전화 또는 이메일)", body: "상담 내용",
      submit: "접수하기", cancel: "취소", saved: "접수되었습니다. 접수번호 {no}", approval: "대표 최종 승인 대상입니다 — 접수번호 {no}",
      err: "잠시 후 다시 시도해 주세요. 전화 02-1544-7668 · godori@aidodo.kr", need: "이름·연락처·내용을 모두 입력해 주세요.",
      consent: "개인정보 수집·이용에 동의합니다 (필수). 이름·회사명·연락처·상담 내용을 상담 응대와 회신 목적으로만 수집·이용하고, 목적이 끝나면 파기합니다.",
      consentErr: "개인정보 수집·이용 동의가 필요합니다.",
      greeting: "안녕하세요. {site} AI 상담입니다. 무엇이든 물어보세요.", typing: "답변 작성 중",
      greetingManager: "안녕하세요. 고도리입니다. AIDODO 영업대표로 11대 핵심 플랫폼 통합 안내·조율을 맡고 있습니다. 상담·접수는 도리(Dori), 외부 AI 비서 연결은 도도(Dodo)입니다. 무엇이 궁금하신가요?",
      faq: "자주 묻는 질문", approvalBadge: "대표 최종 승인 필요", priceNote: "공개 표기 기준 · 확정 견적 아님" },
    en: { open: "AI chat", title: "Dori", sub: "{site} · {agent}", ph: "Ask anything", send: "Send",
      talk: "Request consultation", full: "Full screen", close: "Close", minim: "Minimise",
      q1: "What can you help with?", q2: "What does it cost?", q3: "I want to talk to a person",
      intakeTitle: "Consultation request", name: "Name / Company", contact: "Contact (phone or email)", body: "Summary",
      submit: "Submit", cancel: "Cancel", saved: "Received. Receipt {no}", approval: "Needs owner approval — receipt {no}",
      err: "Please try again shortly. Phone 02-1544-7668 · godori@aidodo.kr", need: "Please fill in name, contact and summary.",
      consent: "I agree to the collection and use of my personal information (required). Name, company, contact and message are used only to answer this enquiry and are deleted once that purpose is served.",
      consentErr: "Please agree to the collection and use of your personal information.",
      greeting: "Hi, this is {site} AI support. Ask me anything.", typing: "Writing a reply",
      greetingManager: "Hi, I'm GoDori, the AIDODO sales representative guiding all eleven platforms. Enquiries come through Dori; external AI assistants connect through Dodo. What would you like to know?",
      faq: "FAQ", approvalBadge: "Owner approval required", priceNote: "Site listing · not a final quote" },
    ja: { open: "AI相談", title: "ドリ(Dori)", sub: "{site} · {agent}", ph: "ご質問をお書きください", send: "送信",
      talk: "相談受付", full: "全画面", close: "閉じる", minim: "最小化",
      q1: "何をお手伝いできますか？", q2: "料金を知りたい", q3: "担当者と話したい",
      intakeTitle: "相談受付", name: "お名前 / 会社名", contact: "連絡先（電話またはメール）", body: "相談内容",
      submit: "受付ける", cancel: "キャンセル", saved: "受付けました。受付番号 {no}", approval: "代表の最終承認対象です — 受付番号 {no}",
      err: "しばらくして再試行してください。電話 02-1544-7668 · godori@aidodo.kr", need: "お名前・連絡先・内容をご入力ください。",
      consent: "個人情報の収集・利用に同意します（必須）。お名前・会社名・ご連絡先・相談内容は、お問い合わせ対応と返信の目的にのみ利用し、目的を果たした後に削除します。",
      consentErr: "個人情報の収集・利用への同意が必要です。",
      greeting: "こんにちは。{site} のAI相談です。お気軽にご質問ください。", typing: "回答を作成中",
      greetingManager: "こんにちは。ゴドリです。AIDODO 営業代表として11大プラットフォームの統合案内・調整を担当します。相談・受付は ドリ(Dori)、外部AIは ドド(Dodo) からつながります。何をお知りになりたいですか？",
      faq: "よくある質問", approvalBadge: "代表の最終承認が必要", priceNote: "公開表示基準 · 確定見積ではありません" },
    vi: { open: "Tư vấn AI", title: "Dori", sub: "{site} · {agent}", ph: "Nhập câu hỏi của bạn", send: "Gửi",
      talk: "Gửi yêu cầu", full: "Toàn màn hình", close: "Đóng", minim: "Thu nhỏ",
      q1: "Bạn cần hỗ trợ gì?", q2: "Chi phí bao nhiêu?", q3: "Tôi muốn gặp người phụ trách",
      intakeTitle: "Gửi yêu cầu tư vấn", name: "Tên / Công ty", contact: "Liên hệ (điện thoại hoặc email)", body: "Nội dung",
      submit: "Gửi", cancel: "Hủy", saved: "Đã tiếp nhận. Số {no}", approval: "Cần đại diện phê duyệt — số {no}",
      err: "Vui lòng thử lại sau. Điện thoại 02-1544-7668 · godori@aidodo.kr", need: "Vui lòng nhập tên, liên hệ và nội dung.",
      consent: "Tôi đồng ý việc thu thập và sử dụng thông tin cá nhân (bắt buộc). Tên, công ty, liên hệ và nội dung chỉ được dùng để tư vấn và phản hồi, và sẽ được xóa khi mục đích hoàn thành.",
      consentErr: "Vui lòng đồng ý việc thu thập và sử dụng thông tin cá nhân.",
      greeting: "Xin chào, đây là tư vấn AI của {site}. Hãy đặt câu hỏi.", typing: "Đang soạn trả lời",
      greetingManager: "Xin chào, tôi là GoDori, đại diện kinh doanh AIDODO, hướng dẫn và điều phối 11 nền tảng cốt lõi. Kênh tiếp nhận là Dori; trợ lý AI bên ngoài kết nối qua Dodo. Bạn muốn biết điều gì?",
      faq: "Câu hỏi thường gặp", approvalBadge: "Cần đại diện phê duyệt", priceNote: "Theo công bố · không phải báo giá cuối" },
    zh: { open: "AI 咨询", title: "多莉(Dori)", sub: "{site} · {agent}", ph: "请输入您的问题", send: "发送",
      talk: "提交咨询", full: "全屏", close: "关闭", minim: "最小化",
      q1: "需要什么帮助？", q2: "价格是多少？", q3: "我想联系负责人",
      intakeTitle: "提交咨询", name: "姓名 / 公司", contact: "联系方式（电话或邮箱）", body: "咨询内容",
      submit: "提交", cancel: "取消", saved: "已受理。受理编号 {no}", approval: "需代表最终审批 — 受理编号 {no}",
      err: "请稍后重试。电话 02-1544-7668 · godori@aidodo.kr", need: "请填写姓名、联系方式与内容。",
      consent: "我同意收集和使用个人信息（必填）。姓名、公司、联系方式与咨询内容仅用于咨询回应与回复，达成目的后即删除。",
      consentErr: "请同意收集和使用个人信息。",
      greeting: "您好，这里是 {site} AI 咨询。请随时提问。", typing: "正在撰写回复",
      greetingManager: "您好，我是 高多莉(GoDori)，AIDODO 销售代表，负责 11 大核心平台的统一说明与协调。咨询受理渠道是 多莉(Dori)，外部 AI 通过 多多(Dodo) 接入。您想了解什么？",
      faq: "常见问题", approvalBadge: "需代表最终审批", priceNote: "公开标价 · 非最终报价" }
  };
  function t(key, vars) {
    var pack = T[LANG] || T.ko;
    var s = pack[key] !== undefined ? pack[key] : (T.ko[key] || key);
    if (vars) for (var k in vars) s = s.replace("{" + k + "}", vars[k]);
    return s;
  }
  function agentName(id) { var a = AGENT[id] || AGENT.manager; return a[LANG] || a.en || a.ko; }
  function agentNum(id) { var a = AGENT[id] || AGENT.manager; return a.num; }

  var state = { open: false, agent: SITE === "aidodo" ? "manager" : SITE, history: [], sending: false, lastCategory: "기타 문의", lastText: "", intake: false };

  // ── Shadow DOM ────────────────────────────────────────
  var host = document.createElement("div");
  host.setAttribute("data-aidodo-cs", SITE);
  host.style.cssText = "position:fixed;inset:auto 0 0 auto;z-index:2147483000;width:0;height:0";
  document.body.appendChild(host);
  var root = host.attachShadow({ mode: "open" });

  var high = OFFSET === "high" || OFFSET === "top";
  var css = ""
    + ":host{all:initial}"
    + "*{box-sizing:border-box;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI','Apple SD Gothic Neo','Malgun Gothic','Noto Sans KR',sans-serif}"
    + ".wrap{position:fixed;right:16px;bottom:calc(18px + env(safe-area-inset-bottom,0px));display:flex;flex-direction:column;align-items:flex-end;gap:10px;z-index:2147483000}"
    + ".wrap.high{bottom:calc(104px + env(safe-area-inset-bottom,0px))}"
    + ".fab{display:inline-flex;align-items:center;gap:9px;border:0;border-radius:999px;padding:12px 18px;background:linear-gradient(135deg,#0f1e40,#1b315f);color:#fff;font-weight:800;font-size:14px;cursor:pointer;box-shadow:0 12px 30px rgba(15,30,64,.28);min-height:52px;line-height:1}"
    + ".fab:hover{transform:translateY(-1px)}"
    + ".fab .dot{width:9px;height:9px;border-radius:50%;background:#2dd4bf;box-shadow:0 0 0 4px rgba(45,212,191,.25)}"
    + ".panel{width:min(374px,calc(100vw - 24px));height:min(560px,calc(100vh - 130px));background:#fff;border:1px solid #d9dfec;border-radius:18px;box-shadow:0 24px 60px rgba(15,30,64,.28);display:none;flex-direction:column;overflow:hidden}"
    + ".panel.open{display:flex}"
    + ".head{background:linear-gradient(120deg,#0f1e40,#1b315f);color:#fff;padding:12px 14px;display:flex;align-items:center;gap:10px}"
    + ".ava{width:36px;height:36px;border-radius:11px;background:#0F172A;display:grid;place-items:center;flex:none;overflow:hidden}"
    + ".ava svg{width:100%;height:100%;display:block}"
    + ".head .txt{min-width:0;flex:1}"
    + ".head b{display:block;font-size:14px;line-height:1.25}"
    + ".head small{display:block;font-size:11.5px;color:#c6d2e8;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}"
    + ".icobtn{border:1px solid rgba(255,255,255,.35);background:rgba(255,255,255,.1);color:#fff;border-radius:9px;min-height:32px;padding:4px 9px;font-size:12px;font-weight:700;cursor:pointer}"
    + ".icobtn:hover{background:rgba(255,255,255,.22)}"
    + ".log{flex:1;overflow-y:auto;padding:12px;background:#f5f7fc;display:flex;flex-direction:column;gap:10px}"
    + ".msg{max-width:88%;font-size:13.5px;line-height:1.5;padding:10px 12px;border-radius:12px;background:#fff;border:1px solid #d9dfec;color:#111f3c;white-space:pre-wrap;overflow-wrap:anywhere}"
    + ".msg.me{align-self:flex-end;background:#1b315f;color:#fff;border-color:#1b315f;border-radius:12px 4px 12px 12px}"
    + ".msg.ai{border-radius:4px 12px 12px 12px}"
    + ".msg .tag{display:inline-block;font-size:10.5px;font-weight:800;padding:2px 7px;border-radius:999px;background:#fdf0dc;color:#a45a07;margin-bottom:5px}"
    + ".msg .price{margin-top:7px;border-left:3px solid #0e9f8a;background:#f6fdfb;padding:7px 9px;border-radius:8px;font-size:12.5px}"
    + ".msg .price b{display:block;font-size:11px;color:#06705f;margin-bottom:2px}"
    + ".msg .note{display:block;margin-top:5px;font-size:11px;color:#6b7891}"
    + ".chips{display:flex;gap:6px;flex-wrap:wrap;padding:8px 10px 0;background:#f5f7fc}"
    + ".chip{border:1px solid #d9dfec;background:#fff;border-radius:999px;padding:6px 10px;font-size:12px;font-weight:650;color:#33415c;cursor:pointer}"
    + ".chip:hover{border-color:#0e9f8a}"
    + ".form{display:flex;gap:8px;padding:10px;background:#fff;border-top:1px solid #e6ebf5}"
    + ".form textarea{flex:1;min-width:0;resize:none;border:1px solid #d9dfec;border-radius:10px;padding:9px 11px;font-size:13.5px;min-height:44px;max-height:96px;background:#fff;color:#111f3c}"
    + ".send{border:0;background:#0e9f8a;color:#fff;border-radius:10px;font-weight:800;font-size:13.5px;padding:0 14px;cursor:pointer;min-height:44px;flex:none}"
    + ".send:disabled{opacity:.55;cursor:default}"
    + ".foot{display:flex;gap:6px;justify-content:space-between;align-items:center;padding:0 10px 9px;background:#fff}"
    + ".link{border:0;background:transparent;color:#06705f;font-weight:750;font-size:12px;cursor:pointer;padding:5px 4px;min-height:30px}"
    + ".link:hover{text-decoration:underline}"
    + ".intake{display:none;padding:12px;background:#fff;border-top:1px solid #e6ebf5;overflow-y:auto}"
    + ".intake.open{display:block}"
    + ".panel.intake-open .chips,.panel.intake-open .form{display:none}"
    + ".panel.intake-open .log{max-height:96px}"
    + ".panel.intake-open .intake{flex:1}"
    + ".intake label{display:block;font-size:11.5px;font-weight:750;color:#5a6883;margin:8px 0 4px}"
    + ".intake input,.intake textarea{width:100%;border:1px solid #d9dfec;border-radius:9px;padding:8px 10px;font-size:13px;background:#fff;color:#111f3c}"
    + ".intake textarea{min-height:64px;resize:vertical}"
    + ".consent{display:flex;gap:7px;align-items:flex-start;margin-top:10px;font-size:11.5px;line-height:1.5;color:#33415c;font-weight:600;cursor:pointer}"
    + ".consent input{width:16px;height:16px;margin:2px 0 0;flex:none;accent-color:#0e9f8a}"
    + ".consent[aria-invalid=true] span{color:#a8231c}"
    + ".row{display:flex;gap:7px;justify-content:flex-end;margin-top:10px}"
    + ".btn2{border:1px solid #d9dfec;background:#f5f7fc;border-radius:9px;padding:8px 12px;font-size:12.5px;font-weight:750;cursor:pointer;min-height:38px;color:#33415c}"
    + ".btn2.primary{background:#0e9f8a;border-color:#0e9f8a;color:#fff}"
    + ".err{color:#a8231c;font-size:12px;margin-top:7px;display:none}"
    + ".toast{position:absolute;left:50%;transform:translateX(-50%);bottom:14px;background:#0f1e40;color:#fff;font-size:12px;padding:8px 12px;border-radius:999px;opacity:0;pointer-events:none;transition:opacity .2s;max-width:90%;text-align:center}"
    + ".toast.show{opacity:1}"
    + ".typing{display:inline-flex;gap:4px}.typing i{width:6px;height:6px;border-radius:50%;background:#8b98b0;animation:b 1s infinite}.typing i:nth-child(2){animation-delay:.2s}.typing i:nth-child(3){animation-delay:.4s}@keyframes b{0%,80%,100%{opacity:.3}40%{opacity:1}}"
    + "@media (max-width:560px){.wrap{right:10px;bottom:calc(10px + env(safe-area-inset-bottom,0px))}.wrap.high{bottom:calc(84px + env(safe-area-inset-bottom,0px))}"
    + ".panel{position:fixed;left:8px;right:8px;bottom:calc(8px + env(safe-area-inset-bottom,0px));width:auto;height:min(72vh,560px)}"
    + ".fab{padding:11px 16px;font-size:13.5px}}"
    + "@media (max-width:768px){.wrap.hidefab .fab{display:none!important}}"
    + "@media (prefers-reduced-motion:reduce){*{transition:none!important;animation:none!important}}";

  /* 도리(Dori) 아바타 — 글자 타일 대신 AIDODO 브랜드 마크(SVG). 저장소 이미지 없이 어디서나 깨지지 않는다. */
  var AVA_SVG = '<svg viewBox="0 0 64 64" role="img" aria-label="AIDODO Dori" focusable="false"><rect width="64" height="64" rx="13" fill="#0F172A"/><path d="M18 45 32 18l14 27" stroke="#fff" stroke-width="4.2" fill="none"/><rect x="42" y="43" width="8" height="8" fill="#B08344"/></svg>';

  var wrap = document.createElement("div");
  wrap.className = "wrap" + (high ? " high" : "") + (HIDE_MOBILE_FAB ? " hidefab" : "");
  wrap.innerHTML = ""
    + '<button class="fab" type="button" aria-label="' + t("open") + '"><span class="dot" aria-hidden="true"></span><span class="fab-txt">' + t("open") + "</span></button>"
    + '<section class="panel" role="dialog" aria-modal="false" aria-label="' + t("title") + '">'
    +   '<header class="head">'
    +     '<div class="ava" aria-hidden="true">' + AVA_SVG + '</div>'
    +     '<div class="txt"><b class="h-title">' + t("title") + '</b><small class="h-sub">' + t("sub", { site: SITE_LABEL[SITE], agent: agentName(state.agent) }) + "</small></div>"
    +     '<button class="icobtn" type="button" data-act="full" title="' + t("full") + '">⤢</button>'
    +     '<button class="icobtn" type="button" data-act="close" title="' + t("close") + '">✕</button>'
    +   "</header>"
    +   '<div class="log" role="log" aria-live="polite"></div>'
    +   '<div class="chips">'
    +     '<button class="chip" type="button" data-q="' + t("q1") + '">' + t("q1") + "</button>"
    +     '<button class="chip" type="button" data-q="' + t("q2") + '">' + t("q2") + "</button>"
    +     '<button class="chip" type="button" data-q="' + t("q3") + '">' + t("q3") + "</button>"
    +   "</div>"
    +   '<form class="form"><textarea rows="1" class="inp" placeholder="' + t("ph") + '" aria-label="' + t("ph") + '"></textarea>'
    +     '<button class="send" type="submit">' + t("send") + "</button></form>"
    +   '<div class="foot"><button class="link" type="button" data-act="intake">' + t("talk") + '</button>'
    +     '<a class="link" data-faq="1" href="https://cs.aidodo.kr/#faq" target="_blank" rel="noopener">' + t("faq") + '</a>' + '<button class="link" type="button" data-act="full2">' + t("full") + " ↗</button></div>"
    +   '<div class="intake" aria-label="' + t("intakeTitle") + '">'
    +     '<label>' + t("name") + '<input class="i-name" autocomplete="name"></label>'
    +     '<label>' + t("contact") + '<input class="i-contact" inputmode="email" autocomplete="email"></label>'
    +     '<label>' + t("body") + '<textarea class="i-body"></textarea></label>'
    +     '<label class="consent"><input type="checkbox" class="i-consent"><span>' + t("consent") + '</span></label>'
    +     '<p class="err"></p>'
    +     '<div class="row"><button class="btn2" type="button" data-act="cancel">' + t("cancel") + '</button>'
    +       '<button class="btn2 primary" type="button" data-act="submit">' + t("submit") + "</button></div>"
    +   "</div>"
    +   '<div class="toast" role="status"></div>'
    + "</section>";

  var style = document.createElement("style");
  style.textContent = css;
  root.appendChild(style);
  root.appendChild(wrap);

  var elPanel = wrap.querySelector(".panel");
  var elFab = wrap.querySelector(".fab");
  var elLog = wrap.querySelector(".log");
  var elInp = wrap.querySelector(".inp");
  var elForm = wrap.querySelector(".form");
  var elIntake = wrap.querySelector(".intake");
  var elErr = wrap.querySelector(".err");
  var elToast = wrap.querySelector(".toast");
  var elSub = wrap.querySelector(".h-sub");

  function toast(msg) {
    elToast.textContent = msg;
    elToast.classList.add("show");
    setTimeout(function () { elToast.classList.remove("show"); }, 3600);
  }
  function scrollLog() { elLog.scrollTop = elLog.scrollHeight; }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }

  function addMsg(kind, html) {
    var d = document.createElement("div");
    d.className = "msg " + kind;
    d.innerHTML = html;
    elLog.appendChild(d);
    scrollLog();
    return d;
  }
  function addAi(html) { return addMsg("ai", html); }

  function greeting() {
    addAi(esc(state.agent === "manager" ? t("greetingManager") : t("greeting", { site: SITE_LABEL[SITE] })));
  }

  function openPanel() {
    if (state.open) return;
    state.open = true;
    elPanel.classList.add("open");
    elFab.style.display = "none";
    if (!elLog.children.length) greeting();
    setTimeout(function () { elInp.focus(); }, 60);
  }
  function closePanel() {
    state.open = false;
    elPanel.classList.remove("open");
    elFab.style.display = "";
  }
  function goFull() {
    location.href = SITE_PAGE + "?site=" + encodeURIComponent(SITE) + "&lang=" + encodeURIComponent(LANG);
  }

  async function ask(text) {
    text = String(text || "").trim();
    if (!text || state.sending) return;
    state.sending = true;
    addMsg("me", esc(text));
    state.lastText = text;
    var bubble = addAi('<span class="typing" aria-label="' + t("typing") + '"><i></i><i></i><i></i></span>');
    try {
      var res = await fetch(API + "/v1/cs/chat", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ site: SITE, lang: LANG, agent_id: state.agent, message: text, history: state.history.slice(-4) })
      });
      if (!res.ok) throw new Error("http_" + res.status);
      var data = await res.json();
      bubble.remove();
      var html = "";
      var paras = (data.reply && data.reply.paragraphs) || [];
      paras.forEach(function (p) { if (p.type === "li") html += "· " + esc(p.text) + "\n"; else if (p.type === "tag") html += '<span class="tag">' + esc(p.text) + "</span>"; else html += esc(p.text) + "\n"; });
      if (data.reply && data.reply.price) {
        html += '<div class="price"><b>' + esc(data.reply.price.title) + "</b>" + esc(data.reply.price.text) + "</div>";
        if (data.reply.price_note) html += '<span class="note">' + esc(data.reply.price_note) + "</span>";
      }
      if (data.intent && data.intent.needs_owner_approval) html += '<span class="tag">' + esc(t("approvalBadge")) + "</span>\n";
      var recs = data.recommended_platforms || [];
      if (recs.length) html += '<span class="note">' + esc(recs.map(function (r) { return r.name; }).join(" · ")) + "</span>";
      addAi(html.trim() || esc(text));
      if (data.agent && data.agent.id) state.agent = data.agent.id;
      if (data.intent && data.intent.category) state.lastCategory = data.intent.category;
      elSub.textContent = t("sub", { site: SITE_LABEL[SITE], agent: agentName(state.agent) });
      state.history.push({ role: "user", content: text }, { role: "assistant", content: paras.map(function (p) { return p.text; }).join(" ") });
    } catch (e) {
      bubble.remove();
      addAi(esc(t("err")));
    } finally {
      state.sending = false;
      elInp.focus();
    }
  }

  async function submitIntake() {
    var name = wrap.querySelector(".i-name").value.trim();
    var contact = wrap.querySelector(".i-contact").value.trim();
    var body = wrap.querySelector(".i-body").value.trim() || state.lastText;
    var consentBox = wrap.querySelector(".i-consent");
    var consentLabel = wrap.querySelector(".consent");
    elErr.style.display = "none";
    if (!name || !contact || !body) { elErr.textContent = t("need"); elErr.style.display = "block"; return; }
    // 개인정보 수집·이용 동의는 필수 — 미체크면 서버로 보내지 않고 접수 폼에서 막는다.
    if (!consentBox.checked) {
      consentLabel.setAttribute("aria-invalid", "true");
      elErr.textContent = t("consentErr");
      elErr.style.display = "block";
      consentBox.focus();
      return;
    }
    consentLabel.removeAttribute("aria-invalid");
    var btn = wrap.querySelector('[data-act="submit"]');
    btn.disabled = true;
    try {
      var res = await fetch(API + "/v1/cs/consultations", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ site: SITE, lang: LANG, category: state.lastCategory, agent_id: state.agent, summary: body, customer_name: name, customer_contact: contact, privacy_consent: true, privacy_consent_at: new Date().toISOString() })
      });
      var data = await res.json().catch(function () { return {}; });
      if (!res.ok) { elErr.textContent = t("err"); elErr.style.display = "block"; return; }
      wrap.querySelector(".i-name").value = "";
      wrap.querySelector(".i-contact").value = "";
      wrap.querySelector(".i-body").value = "";
      consentBox.checked = false;
      elIntake.classList.remove("open");
      elPanel.classList.remove("intake-open");
      var msg = data.needs_owner_approval ? t("approval", { no: data.receipt_no }) : t("saved", { no: data.receipt_no });
      addAi(esc(msg));
      toast(msg);
    } catch (e) {
      elErr.textContent = t("err");
      elErr.style.display = "block";
    } finally {
      btn.disabled = false;
    }
  }

  elFab.addEventListener("click", openPanel);
  wrap.addEventListener("click", function (e) {
    var b = e.target.closest("[data-act],[data-q]");
    if (!b) return;
    if (b.dataset.q) { ask(b.dataset.q); return; }
    var act = b.dataset.act;
    if (act === "close") closePanel();
    else if (act === "full" || act === "full2") goFull();
    else if (act === "intake") { elIntake.classList.toggle("open"); elPanel.classList.toggle("intake-open", elIntake.classList.contains("open")); if (elIntake.classList.contains("open")) wrap.querySelector(".i-name").focus(); }
    else if (act === "cancel") { elIntake.classList.remove("open"); elPanel.classList.remove("intake-open"); }
    else if (act === "submit") submitIntake();
  });
  elForm.addEventListener("submit", function (e) { e.preventDefault(); var v = elInp.value; elInp.value = ""; ask(v); });
  elInp.addEventListener("keydown", function (e) { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); var v = elInp.value; elInp.value = ""; ask(v); } });
  root.addEventListener("keydown", function (e) { if (e.key === "Escape") closePanel(); });

  // 호스트 사이트에서 제어할 수 있게 공개
  window.AIDODOCS = {
    open: openPanel,
    close: closePanel,
    ask: ask,
    site: SITE,
    lang: LANG
  };
})();
