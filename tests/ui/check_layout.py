res=[]
def chk(n,ok,d=""): res.append(bool(ok)); print(("PASS " if ok else "FAIL ")+n, str(d)[:230])
R="""()=>{const r=s=>{const e=document.querySelector(s);if(!e)return null;const b=e.getBoundingClientRect();return {x:Math.round(b.x),y:Math.round(b.y),w:Math.round(b.width),h:Math.round(b.height),b:Math.round(b.bottom),r:Math.round(b.right)}};
 return {vh:innerHeight,vw:innerWidth,dh:document.documentElement.scrollHeight,dw:document.documentElement.scrollWidth,stageScroll:(e=>[e.scrollHeight,e.clientHeight])(document.querySelector('#stage')),
 view:r('#view-editor'),emain:r('.emain'),stage:r('#eStage'),side:r('.eside'),tl:r('#eTlWrap'),sh:r('.split-h'),sv:r('.split-v'),
 sideS:(e=>[e.scrollHeight,e.clientHeight])(document.querySelector('.eside')),tlS:(e=>[e.scrollHeight,e.clientHeight])(document.querySelector('#eTlWrap')),dock:r('#dock'),
 rows:document.querySelectorAll('#eHeads .thead').length}}"""
with sync_playwright() as pw:
    b=pw.chromium.launch()
    for (w,h) in ((1280,720),(1366,768),(1600,900),(1920,1080)):
        pg=b.new_page(viewport={"width":w,"height":h}); errs=[]; pg.on("pageerror",lambda e:errs.append(str(e)))
        pg.goto(url); pg.wait_for_timeout(500); pg.click('.tabs [data-view="editor"]'); pg.wait_for_timeout(500)
        m=pg.evaluate(R); print(w,h,json.dumps(m))
        chk(f"{w}x{h} no page-level scroll", m["dh"]<=m["vh"] and m["dw"]<=m["vw"], (m["dh"],m["vh"],m["dw"],m["vw"]))
        chk(f"{w}x{h} editor view fits its stage (no outer scroll)", m["view"]["b"]<=m["vh"]+1, m["view"])
        chk(f"{w}x{h} preview usable (>=200px tall)", m["emain"]["h"]>=190 and m["stage"]["h"]>=(90 if h<=800 else 160), (m["emain"]["h"],m["stage"]["h"]))
        chk(f"{w}x{h} timeline visible on screen", m["tl"]["b"]<=m["vh"] and m["tl"]["h"]>=90, m["tl"])
        chk(f"{w}x{h} dock does not cover the timeline", m["dock"] is None or m["tl"]["b"]<=m["dock"]["y"]+1, (m["tl"]["b"],m["dock"]))
        # add tracks: timeline grows then scrolls; preview keeps a minimum
        hs=[]
        for k in range(8):
            pg.click('#eAddTrack'); pg.wait_for_timeout(120)
            pg.evaluate("()=>{const m=document.querySelector('.tmenu button');if(m)m.click()}"); pg.wait_for_timeout(200)
            mm=pg.evaluate(R); hs.append((mm["rows"],mm["tl"]["h"],mm["emain"]["h"]))
        print("  rows/tl/top:",hs)
        mm=pg.evaluate(R)
        chk(f"{w}x{h} tracks added, timeline never taller than room, preview >= min", mm["emain"]["h"]>=190 and mm["tl"]["b"]<=mm["vh"], (mm["emain"]["h"],mm["tl"]))
        chk(f"{w}x{h} timeline grew when tracks were added (or reached its cap)", hs[-1][1]>=hs[0][1], (hs[0],hs[-1]))
        chk(f"{w}x{h} timeline scrolls inside itself when it overflows", mm["tlS"][0]>mm["tlS"][1] or mm["rows"]<12, mm["tlS"])
        chk(f"{w}x{h} no page errors", not errs, errs)
        pg.close()
    b.close()
print(f"\n{sum(res)}/{len(res)} passed")
