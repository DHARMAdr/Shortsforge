/* voice.js - talk instead of typing (the microphone button in the chat).
   WHY: you asked to give commands by voice. The recording is turned into text on your PC
        (Whisper), so nothing is sent to the internet.
   HOW: record the microphone, stop after a short silence (or a second press), send the sound to
        /api/voice, put the words in the box and (optionally) send them.
   HOW TO IMPROVE: a push-to-talk keyboard shortcut; a wake word like "Hey Forge". */
(() => {
  const SF = window.SF, $ = s => document.querySelector(s);
  const mics = [$('#mic'), $('#dockMic')], state = $('#micState');
  // the words go to the command bar when it is showing, otherwise to the chat box
  const target = () => ($('#dock').hidden ? $('#chatInput') : $('#dockInput'));
  // v0.38 MIC LOOK (from "Reusable Voice Assistant Button" plan, appearance only). ONE state at a time:
  //   off | listening | processing | speaking | error   -> set as data-vstate on the mic buttons (CSS does the rest).
  // WHY: a plain square told you nothing. Now colour + icon + a word (for screen readers) all change together.
  // HOW: the buttons hold an icon, 2 rings and 5 bars. CSS draws them per state; --lvl (0..1) = real microphone level.
  // This code ONLY changes how the button looks. Recording / recognition below is untouched.
  // TO IMPROVE: drive the speaking bars from the speaker's real audio when a TTS engine that exposes it is added.
  const LABELS = { off: 'Microphone off. Click to turn on', listening: 'Listening. Click to turn off', processing: 'Understanding your command',
                   speaking: 'Forge is speaking. Talk to interrupt', error: 'Microphone problem. Click to try again' };
  let vstate = 'off', vtimer = 0;
  const bars = '<span class="vm-bars" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i></span><span class="vm-rings" aria-hidden="true"></span>';
  const setVState = (name, hold) => {
    clearTimeout(vtimer); vstate = name;
    mics.forEach(m => { m.dataset.vstate = name; m.setAttribute('aria-label', LABELS[name]); m.title = LABELS[name]; m.setAttribute('aria-pressed', name === 'listening' || name === 'speaking' ? 'true' : 'false'); });
    if (name === 'error') vtimer = setTimeout(() => setVState(hands ? 'listening' : 'off'), hold || 3500);
    if (name === 'off') setLevel(0);
  };
  const setLevel = v => mics.forEach(m => m.style.setProperty('--lvl', String(Math.max(0, Math.min(1, v)).toFixed(2))));
  const micText = t => {                                    // old calls: '■' = listening, anything else = off
    mics.forEach(m => { if (!m.querySelector('.vm-bars')) { m.innerHTML = '<span class="vm-ico">' + SF.icons.svg('mic') + '</span>' + bars; m.setAttribute('data-iconed', '1'); } });
    if (vstate === 'processing' || vstate === 'speaking' || vstate === 'error') { if (t !== '■') return; }
    setVState(t === '■' ? 'listening' : 'off');
  };
  // language you speak (Settings > Voice language). Locked on purpose: guessing the language caused the gibberish.
  const lang = () => store('sf-vlang') || 'en-IN';
  const langCode = () => (lang() === 'auto' ? '' : lang());
  let stream = null;                                       // the open microphone (see LISTENER below)
  // v0.32 HANDS-FREE: one click turns the mic ON and it STAYS on (every tab) until you click it OFF.
  // WHY: it used to switch off after each command. HOW: `hands` remembers you want it on; after each sentence is
  //      sent (and after Forge has finished speaking) listening starts again by itself.
  // TO IMPROVE: a wake word ("Hey Forge") so it only reacts when called.
  let hands = false, again = 0;
  const showOn = () => mics.forEach(m => m.classList.toggle('live', hands));
  const listenAgain = () => {                              // wait while Forge talks, then listen again
    clearTimeout(again);
    again = setTimeout(() => {
      if (!hands || live || L.on) return;
      start();
    }, 500);
  };
  mics.forEach(m => { m.hidden = false; });
  micText('🎤');

  const say = text => {
    state.textContent = text; state.hidden = !text;
    const box = $('#dockReply');                                  // the command bar shows the state too
    if (!$('#dock').hidden && text) { box.textContent = text; box.hidden = false; }
  };
  const store = (k, v) => { try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch (e) { return null; } };
  for (const [id, key] of [['#vSend', 'sf-vsend'], ['#vSpeak', 'sf-vspeak']]) {
    const box = $(id), saved = store(key);
    if (saved !== null && saved !== undefined) box.checked = saved === '1'; else if (key === 'sf-vspeak') box.checked = true;   // v0.32: answers are read aloud by default (text is always shown too)
    box.addEventListener('change', () => { store(key, box.checked ? '1' : '0'); if (!box.checked && window.speechSynthesis) speechSynthesis.cancel(); });
  }

  // ---- live typing while you speak ----
  // WHY: you asked that words appear in the box AS you talk. HOW: the browser's SpeechRecognition (uses the internet in
  // Edge/Chrome) gives "interim" words every moment; we show them after the text that was already in the box.
  // If it is missing or fails (no internet, blocked), we fall back to the recorder below (Whisper on your PC).
  // HOW TO IMPROVE: pick the language from a setting; show interim words in grey.
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  let live = null;
  // v0.37: inside the Windows app "live typing" often hears NOTHING (it needs Google's service and fails quietly).
  // HOW: a network error, or two tries with no words, switches to the recorder, which works on your PC without internet.
  let silentTries = 0;
  const useRecorder = () => { window.__sfLiveFailed = true; };
  function startLive() {
    if (!SR) return false;
    const input = target(), base = input.value ? input.value.replace(/\s+$/, '') + ' ' : '';
    let finalText = '', failed = false;
    live = new SR(); live.continuous = true; live.interimResults = true; live.lang = lang() === 'auto' ? (navigator.language || 'en-US') : lang();
    let got = false, watchdog = setTimeout(() => { if (!got && live) { useRecorder(); live.abort(); } }, 8000);
    live.onresult = e => {
      got = true; silentTries = 0;
      let interim = '';
      for (let i = e.resultIndex; i < e.results.length; i++) { const r = e.results[i]; if (r.isFinal) finalText += r[0].transcript; else interim += r[0].transcript; }
      const heard = finalText + interim;
      if (talking() || cooling()) {                           // Forge is talking: only YOU (not its echo) may interrupt
        if (looksLikeForge(heard)) { finalText = ''; return; }            // it only heard itself
        if (talking() && (heard.trim().length >= 3 || SFSpeech.isStop(heard))) hush();
        else return;
      } else if (looksLikeForge(heard)) { finalText = ''; return; }       // v0.39: the tail of Forge's sentence, heard late
      input.value = base + heard; input.dispatchEvent(new Event('input'));
    };
    live.onerror = e => {
      if (hands && (e.error === 'no-speech' || e.error === 'aborted')) return;   // quiet moment: onend restarts it
      failed = true; live = null; micText('🎤'); clearTimeout(watchdog);
      if (e.error === 'not-allowed' || e.error === 'service-not-allowed') { hands = false; showOn(); say('Microphone blocked. Allow it in Windows Settings > Privacy > Microphone.'); setVState('error', 6000); return; }
      say('Live typing is not available (' + e.error + '). Recording instead.'); window.__sfLiveFailed = true;
      if (hands) setTimeout(start, 300); };
    live.onend = () => { clearTimeout(watchdog); if (failed) return; if (!got && ++silentTries >= 2) useRecorder(); live = null; micText(hands ? '■' : '🎤'); say(hands ? 'Mic is ON. Click it again to turn it off.' : ''); input.focus();
      const mine = input.value.slice(base.length).trim();
      if (mine && (hands || $('#vSend').checked)) { const text = input.value; setTimeout(() => { if (input.value === text) { input.value = ''; SF.send(text); } }, hands ? 200 : 900); }
      if (hands) listenAgain(); };
    try { live.start(); } catch (e) { live = null; return false; }
    micText('■'); say(hands ? 'Mic is ON: just talk. Click it again to turn it off.' : 'Listening... your words appear as you speak. Press ■ when done.');
    return true;
  }

  // =====================================================================================================
  // v0.39 LISTENER (the recorder path - what the Windows app really uses).
  // WHY (3 bugs you reported):
  //   1. Forge heard its OWN voice from the speakers and answered itself.
  //   2. After the first command, later ones came out as nonsense or random commands.
  //   3. Words at the start of a sentence were lost because the microphone was switched off and on again each time.
  // ROOT CAUSES:
  //   1. The mic kept recording while Forge spoke, and the answer text was only compared while the voice was still playing.
  //   2. Silence and speaker echo were sent to Whisper, which then invents words (it even repeated my own hint text,
  //      which held command words). Those invented words were run as commands.
  //   3. Every sentence opened a new microphone and a new webm recorder.
  // FIX:
  //   - The microphone is opened ONCE and stays open while the mic button is ON. We cut it into sentences ourselves
  //     (a small "voice detector" on the loudness), keeping 0.5 s from BEFORE the sentence so the first word is kept.
  //   - Only real speech is sent: too short, too quiet or silent pieces are thrown away here (and again on the PC side).
  //   - HALF-DUPLEX: while Forge speaks the listener ignores the room, except a clearly louder, longer voice (you) which
  //     interrupts Forge. After Forge stops it waits 0.8 s so the end of its voice is not heard as a command.
  //   - Whatever is heard is compared with the last answers of Forge; if it looks like them it is dropped (echo guard).
  // HOW TO IMPROVE: a real echo canceller (the browser one is on already), a wake word, a "noise" slider in Settings.
  // =====================================================================================================
  let spoken = '';                                          // what Forge is saying now (short form)
  let recent = [];                                          // the last few full answers (to recognise echoes of them)
  let ttsOn = false, ttsEnded = 0;                          // is Forge speaking, and when did it stop (ms)
  const talking = () => ttsOn || !!(window.speechSynthesis && speechSynthesis.speaking);
  const cooling = () => Date.now() - ttsEnded < 800;        // the tail of Forge's voice is still in the room
  const nearTts = () => talking() || Date.now() - ttsEnded < 2500;   // just after Forge spoke: echo is likely
  // Only compare while the echo is likely. Later on, a command that shares words with Forge's last answer is YOU repeating yourself.
  const looksLikeForge = (text, near = nearTts()) => near && [spoken, ...recent].some(r => r && SFSpeech.isEcho(text, r, true));
  const hush = () => { if (window.speechSynthesis) speechSynthesis.cancel(); ttsOn = false; ttsEnded = Date.now(); if (vstate === 'speaking') setVState(hands ? 'listening' : 'off'); };
  document.addEventListener('keydown', e => { if (e.key === 'Escape') hush(); });

  const L = { ctx: null, node: null, src: null, sink: null, on: false };   // the open microphone
  const wavOf = (frames, rate) => {                         // many small Float32 pieces -> one 16 bit WAV file
    let n = 0; frames.forEach(f => { n += f.length; });
    const pcm = new Int16Array(n); let o = 0;
    frames.forEach(f => { for (let i = 0; i < f.length; i++) { const x = Math.max(-1, Math.min(1, f[i])); pcm[o++] = x < 0 ? x * 32768 : x * 32767; } });
    const buf = new ArrayBuffer(44 + pcm.length * 2), v = new DataView(buf);
    const str = (at, t) => { for (let i = 0; i < t.length; i++) v.setUint8(at + i, t.charCodeAt(i)); };
    str(0, 'RIFF'); v.setUint32(4, 36 + pcm.length * 2, true); str(8, 'WAVE'); str(12, 'fmt '); v.setUint32(16, 16, true);
    v.setUint16(20, 1, true); v.setUint16(22, 1, true); v.setUint32(24, rate, true); v.setUint32(28, rate * 2, true);
    v.setUint16(32, 2, true); v.setUint16(34, 16, true); str(36, 'data'); v.setUint32(40, pcm.length * 2, true);
    new Int16Array(buf, 44).set(pcm);
    return new Blob([buf], { type: 'audio/wav' });
  };
  const shrink = (frame, factor) => {                       // 48 kHz -> 16 kHz by averaging (smaller upload, same words)
    if (factor <= 1) return frame;
    const out = new Float32Array(Math.floor(frame.length / factor));
    for (let i = 0; i < out.length; i++) { let sum = 0; for (let k = 0; k < factor; k++) sum += frame[i * factor + k]; out[i] = sum / factor; }
    return out;
  };

  function closeMic() {
    L.on = false;
    try { if (L.node) { L.node.onaudioprocess = null; L.node.disconnect(); } if (L.src) L.src.disconnect(); if (L.sink) L.sink.disconnect(); } catch (e) { /* already closed */ }
    if (stream) stream.getTracks().forEach(t => t.stop());
    if (L.ctx) L.ctx.close().catch(() => {});
    stream = null; L.ctx = L.node = L.src = L.sink = null; setLevel(0);
  }
  function stop() { if (live) { live.stop(); return; } closeMic(); }

  async function start() {
    if (!window.__sfLiveFailed && startLive()) return;     // live typing first; the listener below is the fallback
    if (L.on) return;
    if (!navigator.mediaDevices || !window.AudioContext) {
      say('This browser does not allow the microphone here (phones need a secure address). Use the microphone key on your phone keyboard instead.');
      return;
    }
    try { stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true } }); }
    catch (e) {
      say(e.name === 'NotFoundError' ? 'No microphone was found.' : 'Microphone blocked. Press Allow when asked, and check Windows Settings > Privacy > Microphone.');
      setVState('error', 6000); hands = false; showOn(); return;
    }
    L.on = true; L.ctx = new (window.AudioContext || window.webkitAudioContext)();
    L.ctx.resume().catch(() => {});
    const rate = L.ctx.sampleRate, factor = rate % 16000 === 0 ? rate / 16000 : 1, outRate = rate / factor;
    L.src = L.ctx.createMediaStreamSource(stream);
    L.node = L.ctx.createScriptProcessor(2048, 1, 1);       // called about every 40 ms with a piece of sound
    L.sink = L.ctx.createGain(); L.sink.gain.value = 0;     // the node must be connected to run; gain 0 = you never hear yourself
    L.src.connect(L.node); L.node.connect(L.sink); L.sink.connect(L.ctx.destination);

    // ---- sentence cutting state ----
    const FRAME = 2048 / rate;                              // seconds per piece
    const PRE = Math.ceil(0.5 / FRAME);                     // pieces kept from before the voice began
    const box = () => target();
    let pre = [], cap = null, floor = 0.01, onCount = 0, bargeCount = 0, busy = false, lastPartial = 0;
    const endQuiet = () => (hands ? 1.0 : 1.4);
    const threshold = () => Math.max(0.015, floor * 3.5);   // "voice" = clearly above the room noise
    const bargeThreshold = () => Math.max(0.05, floor * 8); // while Forge talks only a LOUD close voice counts
    setVState('listening');
    say(hands ? 'Mic is ON: just talk. Click it again to turn it off.' : 'Listening... speak now.');

    const finish = async (c) => {                           // the sentence ended: send the sound, show and run the words
      const seconds = c.frames.length * FRAME, voiced = c.voiced * FRAME;
      if (voiced < 0.35 || c.peak < 0.03) { box().value = c.base.trimEnd(); box().dispatchEvent(new Event('input')); if (!hands) closeMic(), micText('🎤'), say(''); return; }   // too short or too quiet: not speech
      if (vstate !== 'error') setVState('processing');
      say('Writing down what you said...');
      try {
        const res = await fetch('/api/voice?lang=' + encodeURIComponent(langCode() || 'auto'), { method: 'POST', headers: { 'X-Token': SF.token }, body: wavOf(c.frames, outRate) });
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || res.statusText);
        const text = (data.text || '').trim();
        const input = box();
        if (!text || looksLikeForge(text, c.near) || text.split(/\s+/).join('').length < 2) {   // nothing, or only Forge's own voice
          input.value = c.base.trimEnd(); input.dispatchEvent(new Event('input'));
          say(hands ? 'Mic is ON.' : 'I did not catch any words. Try again, a bit closer to the microphone.');
          if (vstate === 'processing') setVState(hands ? 'listening' : 'off');
          if (!hands) { closeMic(); micText('🎤'); } return;
        }
        hush(); say('');
        input.value = c.base + text; input.dispatchEvent(new Event('input'));
        if (!hands) { closeMic(); micText('🎤'); }
        if (hands || $('#vSend').checked) { const out = input.value; setTimeout(() => { if (input.value === out) { input.value = ''; SF.send(out); } }, hands ? 150 : 700); } else input.focus();
        if (vstate === 'processing' && !hands) setVState('off');
      } catch (e) {
        say(e.message); if (vstate === 'processing') setVState(hands ? 'listening' : 'off');
        if (!hands) { closeMic(); micText('🎤'); }
      }
    };
    const partial = async (c) => {                          // quick live words while you are still talking
      if (busy || c.done || c.voiced * FRAME < 0.6) return;
      busy = true;
      try {
        const res = await fetch('/api/voice?partial=1&lang=' + encodeURIComponent(langCode() || 'auto'), { method: 'POST', headers: { 'X-Token': SF.token }, body: wavOf(c.frames.slice(), outRate) });
        const data = await res.json();
        const text = (data.text || '').trim();
        if (!c.done && text && !looksLikeForge(text, c.near)) { box().value = c.base + text; box().dispatchEvent(new Event('input')); }
      } catch (e) { /* the final pass reports a real problem */ }
      busy = false;
    };

    L.node.onaudioprocess = ev => {
      if (!L.on) return;
      const raw = ev.inputBuffer.getChannelData(0), frame = shrink(new Float32Array(raw), factor);
      let sum = 0, peak = 0; for (let i = 0; i < raw.length; i++) { const a = Math.abs(raw[i]); sum += raw[i] * raw[i]; if (a > peak) peak = a; }
      const level = Math.sqrt(sum / raw.length);
      setLevel(Math.min(1, level * 6));                     // the real microphone level drives the button animation
      const speaking = talking();
      // room noise estimate: follows quiet moments (only while nothing is being said)
      if (!cap && !speaking && level < floor * 2.5 + 0.004) floor = floor * 0.95 + level * 0.05; else if (!cap && !speaking) floor = Math.min(0.06, floor + 0.0003);
      if (!(cap && cap.barged) && (speaking || cooling())) {   // HALF-DUPLEX (a capture that YOU started by interrupting goes on normally): Forge is talking (or just stopped)
        pre.push(frame); if (pre.length > PRE) pre.shift();   // keep a short memory: if YOU interrupt, your first word is in it
        if (cap && !cap.barged) { cap = null; }             // a sentence started by the echo is dropped
        bargeCount = speaking && level > bargeThreshold() ? bargeCount + 1 : 0;
        if (bargeCount >= 4 && speaking) { const got = pre.slice(-(bargeCount + 9)); pre = []; hush(); ttsEnded = 0; const used = bargeCount; bargeCount = 0; const b = box(); cap = { near: true, frames: got, voiced: used, peak, quiet: 0, base: b.value ? b.value.replace(/\s+$/, '') + ' ' : '', barged: true, done: false }; if (vstate !== 'error') setVState('listening'); }   // YOU interrupted
        return;
      }
      bargeCount = 0;
      if (!cap) {
        pre.push(frame); if (pre.length > PRE) pre.shift();
        onCount = level > threshold() ? onCount + 1 : 0;
        if (onCount >= 3) {                                 // a voice began (about 0.12 s of clear sound)
          const b = box();
          cap = { near: nearTts(), frames: pre.slice(), voiced: onCount, peak, quiet: 0, base: b.value ? b.value.replace(/\s+$/, '') + ' ' : '', done: false };
          pre = []; onCount = 0; lastPartial = Date.now();
          say('Listening...');
        }
        return;
      }
      cap.frames.push(frame); cap.peak = Math.max(cap.peak, peak);
      if (level > threshold()) { cap.voiced++; cap.quiet = 0; } else cap.quiet += FRAME;
      if (Date.now() - lastPartial > 1400) { lastPartial = Date.now(); partial(cap); }
      if (cap.quiet >= endQuiet() || cap.frames.length * FRAME > 30) {
        const done = cap; done.done = true; cap = null; pre = [];
        finish(done);
      }
    };
  }
  mics.forEach(m => m.addEventListener('click', () => {
    if (hands) { hands = false; showOn(); clearTimeout(again); stop(); hush(); micText('🎤'); say(''); return; }   // click again = OFF
    hands = true; showOn(); start();
  }));

  // read answers aloud (uses the voices that come with Windows)
  addEventListener('sf:sending', () => { if (vstate !== 'error') setVState('processing'); });   // command sent, waiting for Forge
  addEventListener('sf:reply', e => {
    if (vstate === 'processing') setVState(hands ? 'listening' : 'off');
    recent = [String(e.detail || ''), ...recent].slice(0, 3);
    if (!$('#vSpeak').checked || !window.speechSynthesis) return;
    speechSynthesis.cancel();
    spoken = SFSpeech.shortSpoken(e.detail);                 // v0.33: only the main point is read
    recent = [String(e.detail || ''), ...recent].slice(0, 3);   // v0.39: remember full answers so an echo of them is recognised
    const u = new SpeechSynthesisUtterance(spoken);
    ttsOn = true;                                            // v0.39: from now on the listener ignores the room (half-duplex)
    u.onstart = () => { ttsOn = true; setVState('speaking'); };   // switch to SPEAKING only when playback really begins
    u.onend = u.onerror = () => { ttsOn = false; ttsEnded = Date.now(); if (vstate === 'speaking') setVState(hands ? 'listening' : 'off'); };
    speechSynthesis.speak(u);
  });
})();
