import re, json, sys
from playwright.sync_api import sync_playwright
import os
S=os.path.dirname(os.path.abspath(__file__))     # work files live next to this script
url=os.environ.get("SF_URL") or re.search(r'http\S+',open(S+"/server.txt").read()).group(0)   # SF_URL = the address with ?t=<token> that the app prints
init=sys.argv[1] if len(sys.argv)>1 else ''
def m(pg):
    return pg.evaluate("""()=>{const v=document.querySelector('#view-editor');const g=s=>{const e=document.querySelector(s);if(!e)return null;const r=e.getBoundingClientRect();return [Math.round(r.top),Math.round(r.height)]};
      return {top:v.style.getPropertyValue('--top-h'),tl:v.style.getPropertyValue('--tl-h'),emain:g('.emain'),wrap:g('#eTlWrap'),left:g('.eleft'),splitV:g('.split-v'),lock:document.querySelector('#ePanelLock').checked,scrollH:v.scrollHeight,clientH:v.clientHeight, wrapStyle:document.querySelector('#eTlWrap').getAttribute('style'), leftStyle:document.querySelector('.eleft').getAttribute('style')}}""")
with sync_playwright() as p:
    b=p.chromium.launch(); ctx=b.new_context(viewport={'width':1920,'height':1080}); pg=ctx.new_page()
    errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
    if init: pg.add_init_script(init)
    pg.goto(url); pg.wait_for_timeout(1200)
    pg.click('[data-view=editor]'); pg.wait_for_timeout(1500)
    print('before',m(pg))
    sv=pg.query_selector('.split-v'); bb=sv.bounding_box(); print('splitV box',bb)
    if bb:
        x=bb['x']+bb['width']/2; y=bb['y']+bb['height']/2
        pg.mouse.move(x,y); pg.mouse.down(); pg.mouse.move(x,y-120,steps=8); pg.mouse.up(); pg.wait_for_timeout(400)
        print('after drag up 120',m(pg))
    if bb:
        bb=pg.query_selector('.split-v').bounding_box(); x=bb['x']+bb['width']/2; y=bb['y']+5
        pg.mouse.move(x,y); pg.mouse.down(); pg.mouse.move(x,y+150,steps=8); pg.mouse.up(); pg.wait_for_timeout(400)
        print('after drag DOWN 150',m(pg))
    pg.screenshot(path=S+'/split.png')
    print('errs',errs)
