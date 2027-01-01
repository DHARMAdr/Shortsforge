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

  // v0.40: the sound handling now comes from the reusable package (static/va.js = packages/voice-assistant, see
  // tools/sync_voice_package.py): Segmenter cuts sentences, wavFromFrames writes the WAV, Wake is the "Hey Forge" word.
  // WHY: the same code was written twice (here and in the package). One copy = fewer bugs. TO IMPROVE: move the rest of
  //      this file (buttons, live typing) into the package controller too.
  const P = window.SFVoicePkg;
  const L = { ctx: null, node: null, src: null, sink: null, on: false };   // the open microphone
  const wake = new P.Wake({ enabled: store('sf-wake') === '1' });
  document.addEventListener('sf:wake-changed', () => { wake.setEnabled(store('sf-wake') === '1'); say(wake.enabled ? 'Wake word ON: say "Hey Forge" first.' : ''); });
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

    // The Segmenter does: room-noise learning, 0.5 s pre-roll, half-duplex while Forge talks, barge-in, 0.8 s cooldown,
    // and throwing away pieces that are too short or too quiet.
    const FRAME = 2048 / rate;
    const seg = new P.Segmenter({ frameSeconds: FRAME, quietEnd: hands ? 1.0 : 1.4 });
    const box = () => target();
    const baseOf = () => { const b = box(); return b.value ? b.value.replace(/\s+$/, '') + ' ' : ''; };
    let base = '', busy = false, lastPartial = 0, open = false, token = 0;
    setVState('listening');
    say(wake.enabled ? 'Wake word ON: say "Hey Forge", then your command.' : hands ? 'Mic is ON: just talk. Click it again to turn it off.' : 'Listening... speak now.');

    const idle = (msg) => {                                 // nothing to run: back to listening (or off for a single try)
      if (msg !== undefined) say(msg);
      if (vstate === 'processing') setVState(hands ? 'listening' : 'off');
      if (!hands) { closeMic(); micText('🎤'); }
    };
    const give = (text) => {                                // put the words in the box and (usually) send them
      const input = box();
      input.value = base + text; input.dispatchEvent(new Event('input'));
      if (!hands) { closeMic(); micText('🎤'); }
      if (hands || $('#vSend').checked) { const out = input.value; setTimeout(() => { if (input.value === out) { input.value = ''; SF.send(out); } }, hands ? 150 : 700); } else input.focus();
      if (vstate === 'processing' && !hands) setVState('off');
    };
    const finish = async (e) => {                           // one sentence ended: send its sound, then show and run the words
      const mine = ++token;
      if (vstate !== 'error') setVState('processing');
      say('Writing down what you said...');
      try {
        const res = await fetch('/api/voice?lang=' + encodeURIComponent(langCode() || 'auto'), { method: 'POST', headers: { 'X-Token': SF.token }, body: new Blob([P.wavFromFrames(e.frames, outRate)], { type: 'audio/wav' }) });
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || res.statusText);
        const text = (data.text || '').trim(), input = box();
        input.value = base.trimEnd(); input.dispatchEvent(new Event('input'));          // remove the live guess; the real words follow
        if (!text || looksLikeForge(text, e.near) || text.split(/\s+/).join('').length < 2) return idle(hands ? 'Mic is ON.' : 'I did not catch any words. Try again, a bit closer to the microphone.');
        // WAKE WORD: with it ON nothing runs until you said "Hey Forge" (then it stays awake for ~12 s)
        const w = wake.process(text);
        if (w.act === 'ignore') return idle('Say "Hey Forge" first.');
        if (w.act === 'wake') { hush(); idle('Yes? I am listening.'); say('Yes? I am listening.'); return; }
        hush(); say('');
        give(w.text);
      } catch (err) { idle(err.message); }
    };
    const partial = async () => {                           // quick live words while you are still talking
      const snap = seg.snapshot();
      if (busy || !snap || snap.voiced < 0.6 || wake.enabled) return;      // (with the wake word ON we do not show guesses)
      busy = true; const mine = token;
      try {
        const res = await fetch('/api/voice?partial=1&lang=' + encodeURIComponent(langCode() || 'auto'), { method: 'POST', headers: { 'X-Token': SF.token }, body: new Blob([P.wavFromFrames(snap.frames, outRate)], { type: 'audio/wav' }) });
        const text = ((await res.json()).text || '').trim();
        if (open && mine === token && text && !looksLikeForge(text, snap.near)) { box().value = base + text; box().dispatchEvent(new Event('input')); }
      } catch (err) { /* the final pass reports a real problem */ }
      busy = false;
    };

    L.node.onaudioprocess = ev => {
      if (!L.on) return;
      const raw = ev.inputBuffer.getChannelData(0), frame = shrink(new Float32Array(raw), factor);
      let peak = 0; for (let i = 0; i < raw.length; i++) { const a = Math.abs(raw[i]); if (a > peak) peak = a; }
      const level = P.rms(raw);
      setLevel(Math.min(1, level * 6));                     // the real microphone level drives the button animation
      seg.quietEnd = hands ? 1.0 : 1.4;
      seg.setSpeaking(talking());
      for (const e of seg.push(frame, level, peak)) {
        if (e.type === 'barge') { hush(); ttsEnded = 0; base = baseOf(); open = true; lastPartial = Date.now(); if (vstate !== 'error') setVState('listening'); }   // YOU interrupted Forge
        else if (e.type === 'start') { base = baseOf(); open = true; lastPartial = Date.now(); say('Listening...'); }
        else if (e.type === 'dropped') { open = false; box().value = base.trimEnd(); box().dispatchEvent(new Event('input')); if (!hands) { closeMic(); micText('🎤'); say(''); } }
        else if (e.type === 'sentence') { open = false; finish(e); }
      }
      if (open && Date.now() - lastPartial > 1400) { lastPartial = Date.now(); partial(); }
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
