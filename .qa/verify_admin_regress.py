import os, sys, json
os.environ.setdefault("LD_LIBRARY_PATH","/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright
CHROME="/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
OUT="/workspace/work/_sampleqa/live"
ok=True
def check(n,c,d=""):
    global ok
    print(("ok   " if c else "FAIL ")+n, "" if c else d)
    ok = ok and bool(c)
with sync_playwright() as p:
    b=p.chromium.launch(executable_path=CHROME,args=["--no-sandbox"])
    ctx=b.new_context(viewport={"width":1440,"height":900},accept_downloads=True,permissions=["clipboard-read","clipboard-write"])
    pg=ctx.new_page(); errs=[]
    pg.on("console",lambda m:errs.append(m.type+": "+m.text[:200]) if m.type=="error" else None)
    pg.on("pageerror",lambda e:errs.append("pageerror: "+str(e)[:200]))
    pg.goto("https://cloud.aidodo.kr/admin/#db")
    pg.wait_for_selector("#keyInput",timeout=20000)
    pg.fill("#keyInput",os.environ.get("PLATFORM_ADMIN_KEY",""))
    pg.click("#loginBtn")
    pg.wait_for_selector("#dbResults table.tbl",timeout=45000)
    # CSV 내보내기
    try:
        with pg.expect_download(timeout=30000) as dl:
            pg.click("#dbExport")
        d=dl.value
        check("regress: CSV 내보내기 동작", d.suggested_filename.endswith(".csv"), d.suggested_filename)
    except Exception as e:
        check("regress: CSV 내보내기 동작", False, str(e)[:120])
    # 다른 탭 전환
    for v in ["overview","inquiries","trace","sales","geo","cs"]:
        try:
            pg.goto("https://cloud.aidodo.kr/admin/#"+v)
            pg.wait_for_timeout(1200)
            vis = pg.locator("#view-"+v).is_visible() if pg.locator("#view-"+v).count() else False
            check("regress: #%s 화면 열림" % v, vis, "")
        except Exception as e:
            check("regress: #%s 화면 열림" % v, False, str(e)[:120])
    errs=[e for e in errs if "favicon" not in e.lower()]
    check("regress: 콘솔 오류 0", len(errs)==0, errs[:4])
    b.close()
sys.exit(0 if ok else 1)
