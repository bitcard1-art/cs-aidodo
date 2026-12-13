import asyncio, os, json
os.environ["LD_LIBRARY_PATH"] = "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu"
from playwright.async_api import async_playwright

CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
OUT = "/workspace/work/cs-aidodo/.qa/embed8"
os.makedirs(OUT, exist_ok=True)

SITES = [
    ("aidodo", "https://aidodo.kr/"),
    ("axc", "https://axc.aidodo.kr/"),
    ("pro", "https://pro.aidodo.kr/"),
    ("showcase", "https://showcase.aidodo.kr/"),
    ("bpo", "https://bpo.aidodo.kr/"),
    ("pay", "https://pay.aidodo.kr/"),
    ("geo", "https://geo.aidodo.kr/"),
    ("kamf", "https://kamf.aidodo.kr/"),
]
CHAT_SITES = {"aidodo", "kamf"}

OVER = """() => {
  const bad=[]; document.querySelectorAll('body *').forEach(el=>{const r=el.getBoundingClientRect();
    if(r.width>0 && (r.right>window.innerWidth+1.5||r.left<-1.5)){ if(getComputedStyle(el).position!=='fixed') bad.push((el.tagName+'.'+(el.className||'')).slice(0,60)); }});
  return {scrollW:document.documentElement.scrollWidth, innerW:window.innerWidth, bad:bad.slice(0,4)};
}"""

SNAP = """() => {
  const h=document.querySelector('[data-aidodo-cs]'); if(!h) return null;
  const sr=h.shadowRoot;
  const f=sr.querySelector('.fab').getBoundingClientRect();
  const p=sr.querySelector('.panel');
  const pr=p.getBoundingClientRect();
  return {
    fab:{x:Math.round(f.x),y:Math.round(f.y),w:Math.round(f.width),h:Math.round(f.height),right:Math.round(innerWidth-f.right),bottom:Math.round(innerHeight-f.bottom)},
    panelOpen:p.classList.contains('open'),
    panel:{x:Math.round(pr.x),right:Math.round(innerWidth-pr.right),w:Math.round(pr.width),h:Math.round(pr.height),bottom:Math.round(innerHeight-pr.bottom)},
    sub:(sr.querySelector('.h-sub')||{}).textContent||'',
    log:(sr.querySelector('.log')||{innerText:''}).innerText.slice(0,300),
    wrapClass:sr.querySelector('.wrap').className
  };
}"""

# 겹침 판정: 위젯 FAB/패널과 페이지의 고정 요소(지도 줌·하단 바) 사각형 교차
OVERLAP = """() => {
  const h=document.querySelector('[data-aidodo-cs]'); if(!h) return null;
  const sr=h.shadowRoot;
  const fab=sr.querySelector('.fab').getBoundingClientRect();
  const p=sr.querySelector('.panel');
  const panel = p.classList.contains('open') ? p.getBoundingClientRect() : null;
  const inter=(a,b)=> !(a.right<=b.left+0.5||a.left>=b.right-0.5||a.bottom<=b.top+0.5||a.top>=b.bottom-0.5);
  const targets=[];
  const hitSet=new Set();
  document.querySelectorAll('.leaflet-control-zoom, .leaflet-control-zoom a, .leaflet-control-attribution, .leaflet-control, [class*="bottom"], [id*="bottom"], [aria-label*="지도"], [aria-label*="줌"]').forEach(el=>{
    const cs=getComputedStyle(el); if(cs.display==='none'||cs.visibility==='hidden') return;
    const r=el.getBoundingClientRect(); if(r.width<8||r.height<8) return;
    if(r.bottom < innerHeight*0.5) return;
    el.dataset.qaHit='1'; hitSet.add(el);
    const name=(el.tagName+'.'+(el.className||'')).slice(0,50);
    if(targets.some(t=>t.name===name)) return;
    targets.push({name, r:{x:Math.round(r.x),y:Math.round(r.y),w:Math.round(r.width),h:Math.round(r.height)},
      hitFab:inter(fab,r), hitPanel: panel? inter(panel,r) : false});
  });
  hitSet.forEach(el=>{ delete el.dataset.qaHit; });
  return targets;
}"""


async def run_site(b, site, url, width, height, mobile, tag):
    rep = {"site": site, "vp": width, "console": [], "pageerrors": [], "failed": [], "api": {}}
    ctx = await b.new_context(viewport={"width": width, "height": height}, locale="ko-KR",
                              is_mobile=mobile, has_touch=mobile, device_scale_factor=2 if mobile else 1)
    pg = await ctx.new_page()
    pg.on("console", lambda m: rep["console"].append({"t": m.type, "x": m.text[:200]}) if m.type == "error" else None)
    pg.on("pageerror", lambda e: rep["pageerrors"].append(str(e)[:200]))
    pg.on("requestfailed", lambda r: rep["failed"].append(r.url[:140]))
    pg.on("response", lambda r: rep["api"].__setitem__(r.url.split("?")[0], r.status) if "/v1/cs/" in r.url else None)
    await pg.goto(url, wait_until="networkidle", timeout=90000)
    await pg.wait_for_timeout(1500)
    rep["hasWidget"] = await pg.evaluate("() => !!document.querySelector('[data-aidodo-cs]')")
    if not rep["hasWidget"]:
        await ctx.close(); return rep
    rep["closed"] = await pg.evaluate(SNAP)
    rep["overflowClosed"] = await pg.evaluate(OVER)
    rep["overlapClosed"] = await pg.evaluate(OVERLAP)
    await pg.screenshot(path=f"{OUT}/{site}-{tag}-1-closed.png")
    await pg.evaluate("() => document.querySelector('[data-aidodo-cs]').shadowRoot.querySelector('.fab').click()")
    await pg.wait_for_timeout(700)
    rep["open"] = await pg.evaluate(SNAP)
    rep["overflowOpen"] = await pg.evaluate(OVER)
    rep["overlapOpen"] = await pg.evaluate(OVERLAP)
    await pg.screenshot(path=f"{OUT}/{site}-{tag}-2-open.png")
    if site in CHAT_SITES:
        await pg.evaluate("""() => { const sr=document.querySelector('[data-aidodo-cs]').shadowRoot;
          const i=sr.querySelector('.inp'); i.value='서비스 이용료와 상담 절차를 알려 주세요';
          sr.querySelector('.form').dispatchEvent(new Event('submit',{cancelable:true,bubbles:true})); }""")
        await pg.wait_for_timeout(10000)
        rep["logAfterChat"] = await pg.evaluate("() => document.querySelector('[data-aidodo-cs]').shadowRoot.querySelector('.log').innerText.slice(-450)")
        rep["apiAfterChat"] = dict(rep["api"])
        await pg.screenshot(path=f"{OUT}/{site}-{tag}-3-chat.png")
    await ctx.close()
    return rep


async def main():
    all_rep = []
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        for site, url in SITES:
            for width, height, mobile, tag in ((1440, 900, False, "d"), (390, 844, True, "m")):
                try:
                    r = await run_site(b, site, url, width, height, mobile, tag)
                except Exception as e:
                    r = {"site": site, "vp": width, "fatal": str(e)[:300]}
                all_rep.append(r)
                print(json.dumps(r, ensure_ascii=False)[:1200], flush=True)
        await b.close()
    with open(f"{OUT}/report.json", "w") as f:
        json.dump(all_rep, f, ensure_ascii=False, indent=1)
    print("saved", f"{OUT}/report.json")

asyncio.run(main())
