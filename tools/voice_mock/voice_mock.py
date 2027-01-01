# End-to-end voice mock: REAL speech audio (espeak-ng) goes into the page as the microphone; a grammar recogniser (pocketsphinx)
# stands in for Whisper; the real ShortsForge server answers the chat. Checks the half-duplex / echo / barge-in rules.
import re, json, base64, io, sys, wave, array, time
import os
S=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[S]     # work files live next to this script
import tts, jsgf
from playwright.sync_api import sync_playwright
url=os.environ.get("SF_URL") or re.search(r'http\S+',open(S+"/server.txt").read()).group(0)   # SF_URL = the address with ?t=<token> that the app prints
res=[]; ok=lambda n,c: (res.append(bool(c)), print(('PASS ' if c else 'FAIL ')+n))
def wav_b64(text, peak=0.8):
    data,sr=tts.synth(text); a=array.array('h',data); m=max(abs(x) for x in a) or 1
    a=array.array('h',[int(x*peak*32767/m) for x in a]); b=io.BytesIO()
    w=wave.open(b,'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(a.tobytes()); w.close()
    return base64.b64encode(b.getvalue()).decode(), len(a)/sr
INIT="""
window.__ac=new AudioContext(); window.__dest=__ac.createMediaStreamDestination();
navigator.mediaDevices.getUserMedia=async()=>__dest.stream;
window.__play=async(b64,gain)=>{const bin=atob(b64),u=new Uint8Array(bin.length);for(let i=0;i<bin.length;i++)u[i]=bin.charCodeAt(i);
  const buf=await __ac.decodeAudioData(u.buffer);const s=__ac.createBufferSource();s.buffer=buf;const g=__ac.createGain();g.gain.value=gain;s.connect(g);g.connect(__dest);s.start();return buf.duration};
// a little room noise
{const n=__ac.createBufferSource(),b=__ac.createBuffer(1,__ac.sampleRate*2,__ac.sampleRate),d=b.getChannelData(0);for(let i=0;i<d.length;i++)d[i]=(Math.random()*2-1)*0.004;n.buffer=b;n.loop=true;n.connect(__dest);n.start();}
window.__tts=[];window.__cancelsWhileSpeaking=0;
class U{constructor(t){this.text=t}};window.SpeechSynthesisUtterance=U;
const ss={speaking:false,_u:null,_t:0,
  speak(u){this.speaking=true;this._u=u;window.__tts.push(u.text);u.onstart&&u.onstart();window.__pyEcho(u.text);this._t=setTimeout(()=>this._end(),window.__ttsMs||3500)},
  cancel(){if(this.speaking){window.__cancelsWhileSpeaking++;clearTimeout(this._t);this._end()}},
  _end(){const u=this._u;this.speaking=false;this._u=null;u&&u.onend&&u.onend()}};
Object.defineProperty(window,'speechSynthesis',{value:ss});
delete window.SpeechRecognition; delete window.webkitSpeechRecognition;
"""
with sync_playwright() as p:
    b=p.chromium.launch(args=['--autoplay-policy=no-user-gesture-required'])
    ctx=b.new_context(viewport={'width':1366,'height':768}); pg=ctx.new_page(); errs=[]
    pg.on('pageerror',lambda e:errs.append(str(e)))
    chats=[]; voices=[]
    def chat(route):
        r=route.request
        if r.method=='POST' and r.post_data:
            try: chats.append(json.loads(r.post_data).get('text'))
            except Exception: pass
        route.continue_()
    pg.route('**/api/chat',chat)
    def voice(route):
        req=route.request; body=req.post_data_buffer or b''
        text=jsgf.hear_any(body); open(S+'/posted_%d.wav'%len(voices),'wb').write(body); voices.append(('partial' if 'partial=1' in req.url else 'final', text, len(body)))
        route.fulfill(status=200,content_type='application/json',body=json.dumps({'text':text}))
    pg.route('**/api/voice*',voice)
    pg.expose_function('__pyEcho', lambda text: None)   # replaced below (needs the page): play Forge's own voice into the mic
    clips={}
    def echo(text):
        b64,d=wav_b64(text,0.9); pg.evaluate("([b,g])=>__play(b,g)",[b64,0.35])   # quiet: the room hears the speaker, echo cancelling already removed some
    # expose_function can only be registered once, so route through a second hook
    pg.add_init_script(INIT)
    pg.goto(url); pg.wait_for_timeout(1200)
    def say(text, gain=1.0, gap=0.2):
        if text not in clips: clips[text]=wav_b64(text)
        b64,d=clips[text]; pg.evaluate("([b,g])=>__play(b,g)",[b64,gain]); pg.wait_for_timeout(int((d+gap)*1000)); return d
    # connect the echo hook: page calls __pyEcho(text); we poll window.__tts instead (sync API cannot call back into the page from inside a callback)
    pg.click('[data-view=ask]'); pg.wait_for_timeout(400)
    pg.evaluate("window.__vals=[];document.querySelector('#chatInput').addEventListener('input',e=>__vals.push(e.target.value))")
    pg.click('#mic'); pg.wait_for_timeout(900)
    ok('mic LISTENING after click (%s)'%pg.get_attribute('#mic','data-vstate'), pg.get_attribute('#mic','data-vstate')=='listening')
    pg.wait_for_timeout(2500)
    ok('silence for 2.5 s sends nothing to the speech engine', not [v for v in voices if v[0]=='final'] and not chats)
    # 1) first command
    say('open the editor'); pg.wait_for_timeout(2500)
    ok('command 1 reached the chat: %r'%chats, chats[:1]==['open the editor'])
    ok('words appeared in the text box while speaking: %r'%pg.evaluate('__vals.slice(0,3)'), 'open the editor' in pg.evaluate('__vals'))
    # Forge answers aloud (stub 3.5 s). Play its voice into the mic like speakers would.
    t0=time.time()
    while not pg.evaluate("__tts.length") and time.time()-t0<8: pg.wait_for_timeout(200)
    spoken=pg.evaluate("__tts[__tts.length-1]"); print('Forge says:',repr(spoken))
    pg.wait_for_timeout(200)
    if pg.evaluate("__ac && speechSynthesis.speaking"): echo(spoken)
    pg.wait_for_timeout(4800)
    n_after=len(chats)
    ok('Forge heard itself? (must not send again). chats=%r'%chats, n_after==1)
    ok('state back to listening after Forge stops', pg.get_attribute('#mic','data-vstate')=='listening')
    # 2) two commands in a row
    say('zoom in',gap=1.8); say('open settings',gap=2.6)
    ok('2nd and 3rd command both arrive in order: %r'%chats, chats[1:3]==['zoom in','open settings'] or [c for c in chats if c in('zoom in','open settings')]==['zoom in','open settings'])
    # wait for any Forge speech to finish
    pg.wait_for_timeout(5000)
    # 3) barge-in: Forge speaks; the user talks LOUD over it
    pg.evaluate("window.__ttsMs=6000"); before=len(chats); c0=pg.evaluate("__cancelsWhileSpeaking")
    say('undo that',gap=0.1)   # command that triggers an answer
    t0=time.time()
    while not pg.evaluate("speechSynthesis.speaking") and time.time()-t0<8: pg.wait_for_timeout(200)
    pg.wait_for_timeout(600)
    say('zoom out',gain=1.0,gap=2.5)
    ok('speaking over Forge stopped it', pg.evaluate("__cancelsWhileSpeaking")>c0)
    ok('the interrupting words were sent: %r'%chats[before:], 'zoom out' in chats[before:])
    pg.wait_for_timeout(2500)
    # 4) noise burst is not a command
    pg.evaluate("""()=>{const b=__ac.createBuffer(1,__ac.sampleRate,__ac.sampleRate),d=b.getChannelData(0);for(let i=0;i<d.length;i++)d[i]=(Math.random()*2-1)*0.3;const s=__ac.createBufferSource();s.buffer=b;s.connect(__dest);s.start()}""")
    k=len(chats); pg.wait_for_timeout(4000)
    ok('a noise burst did not run anything', len(chats)==k)
    # 5) v0.40 WAKE WORD: with it ON, nothing runs until "hey forge" was said
    pg.evaluate("localStorage.setItem('sf-wake','1'); document.dispatchEvent(new CustomEvent('sf:wake-changed'))")
    k=len(chats); say('zoom in',gap=2.6)
    ok('wake ON: a command without "hey forge" is ignored', len(chats)==k)
    say('hey forge',gap=2.6)
    ok('wake ON: "hey forge" alone runs nothing', len(chats)==k)
    say('zoom out',gap=3.0)
    ok('wake ON: the command after "hey forge" runs: %r'%chats[k:], chats[k:]==['zoom out'])
    pg.evaluate("localStorage.setItem('sf-wake','0'); document.dispatchEvent(new CustomEvent('sf:wake-changed'))")
    pg.screenshot(path=S+'/mock39.png')
    print('chats:',chats); print('voice calls:',[(a,b_) for a,b_,c in voices][:30]); print('errs',errs)
    pg.evaluate("document.querySelector('#mic').click()"); pg.wait_for_timeout(500)
    ok('mic OFF after click', pg.get_attribute('#mic','data-vstate')=='off')
    ok('no page errors', not errs)
print('RESULT', sum(res),'/',len(res))
sys.exit(0 if all(res) else 1)   # v0.40: the build pipeline needs a real exit code
