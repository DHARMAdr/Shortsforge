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
  // an SVG microphone (square while recording) instead of an emoji, so it looks the same everywhere
  const micText = t => mics.forEach(m => { m.innerHTML = SF.icons.svg(t === '■' ? 'square' : 'mic'); m.setAttribute('data-iconed', '1'); /* icons.js must not add a second icon */ m.setAttribute('aria-pressed', t === '■' ? 'true' : 'false'); });
  let recorder = null, stream = null, audio = null, timer = 0;
  // v0.32 HANDS-FREE: one click turns the mic ON and it STAYS on (every tab) until you click it OFF.
  // WHY: it used to switch off after each command. HOW: `hands` remembers you want it on; after each sentence is
  //      sent (and after Forge has finished speaking) listening starts again by itself.
  // TO IMPROVE: a wake word ("Hey Forge") so it only reacts when called.
  let hands = false, again = 0;
  const showOn = () => mics.forEach(m => m.classList.toggle('live', hands));
  const listenAgain = () => {                              // wait while Forge talks, then listen again
    clearTimeout(again);
    again = setTimeout(() => {
      if (!hands || live || recorder) return;
      start();                                              // v0.33: listen even while Forge talks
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
    live = new SR(); live.continuous = true; live.interimResults = true; live.lang = navigator.language || 'en-US';
    let got = false, watchdog = setTimeout(() => { if (!got && live) { useRecorder(); live.abort(); } }, 8000);
    live.onresult = e => {
      got = true; silentTries = 0;
      let interim = '';
      for (let i = e.resultIndex; i < e.results.length; i++) { const r = e.results[i]; if (r.isFinal) finalText += r[0].transcript; else interim += r[0].transcript; }
      const heard = finalText + interim;
      if (talking()) {                                        // v0.33: you spoke over Forge
        if (SFSpeech.isEcho(heard, spoken)) { finalText = ''; return; }   // it only heard itself
        if (heard.trim().split(/\s+/).length >= 2 || SFSpeech.isStop(heard)) hush();
        else return;
      }
      input.value = base + heard; input.dispatchEvent(new Event('input'));
    };
    live.onerror = e => {
      if (hands && (e.error === 'no-speech' || e.error === 'aborted')) return;   // quiet moment: onend restarts it
      failed = true; live = null; micText('🎤'); clearTimeout(watchdog);
      if (e.error === 'not-allowed' || e.error === 'service-not-allowed') { hands = false; showOn(); say('Microphone blocked. Allow it in Windows Settings > Privacy > Microphone.'); return; }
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

  // v0.33: what Forge is saying now (to ignore its own voice) and a way to make it quiet.
  let spoken = '';
  const talking = () => !!(window.speechSynthesis && speechSynthesis.speaking);
  const hush = () => { if (window.speechSynthesis) speechSynthesis.cancel(); };
  document.addEventListener('keydown', e => { if (e.key === 'Escape') hush(); });

  function stop() { if (live) { live.stop(); return; } if (recorder && recorder.state !== 'inactive') recorder.stop(); }

  async function start() {
    if (!window.__sfLiveFailed && startLive()) return;     // live typing first; recorder is the fallback
    if (!navigator.mediaDevices || !window.MediaRecorder) {
      say('This browser does not allow the microphone here (phones need a secure address). Use the microphone key on your phone keyboard instead.');
      return;
    }
    try { stream = await navigator.mediaDevices.getUserMedia({ audio: true }); }
    catch (e) {
      say(e.name === 'NotFoundError' ? 'No microphone was found.' : 'Microphone blocked. Press Allow when asked, and check Windows Settings > Privacy > Microphone.');
      return;
    }
    const chunks = [];
    recorder = new MediaRecorder(stream);
    recorder.ondataavailable = e => chunks.push(e.data);
    recorder.onstop = async () => {
      clearInterval(timer); stream.getTracks().forEach(t => t.stop()); if (audio) audio.close();
      micText(hands ? '■' : '🎤'); recorder = null;
      say('Writing down what you said...');
      try {
        const res = await fetch('/api/voice', { method: 'POST', headers: { 'X-Token': SF.token }, body: new Blob(chunks) });
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || res.statusText);
        if (!data.text) { say(hands ? 'Mic is ON.' : 'I did not catch any words. Try again, a bit closer to the microphone.'); if (hands) listenAgain(); return; }
        if (talking() && SFSpeech.isEcho(data.text, spoken)) { if (hands) listenAgain(); return; }
        hush();
        say('');
        const input = target();
        input.value = (input.value ? input.value + ' ' : '') + data.text;
        input.dispatchEvent(new Event('input'));
        if (hands || $("#vSend").checked) { const text = input.value; setTimeout(() => { if (input.value === text) { input.value = ''; SF.send(text); } }, hands ? 200 : 900); } else input.focus();
        if (hands) listenAgain();   // the words stay visible in the box for a moment, then run
      } catch (e) { say(e.message); if (hands) listenAgain(); }
    };
    recorder.start();
    micText('■');
    say('Listening... press ■ when you are done.');
    // stop by itself: 2 seconds of quiet after you have spoken, or 60 seconds in total
    audio = new AudioContext();
    const meter = audio.createAnalyser(); meter.fftSize = 1024;
    audio.createMediaStreamSource(stream).connect(meter);
    const samples = new Float32Array(meter.fftSize);
    let spoke = false, quiet = 0, total = 0, loud = 0, floor = 1;
    audio.resume().catch(() => {});
    timer = setInterval(() => {
      meter.getFloatTimeDomainData(samples);
      const level = Math.sqrt(samples.reduce((s, x) => s + x * x, 0) / samples.length);
      // v0.33 BARGE-IN: while Forge talks, only a clearly louder, longer sound (you) counts and stops it.
      if (talking()) {
        loud = level > 0.07 ? loud + 1 : 0;
        if (loud < 2) return;
        hush(); spoke = true;
      }
      floor = Math.min(floor, level);                                   // the quietest moment = room noise
      if (level > Math.max(0.008, Math.min(0.025, floor * 3))) { spoke = true; quiet = 0; } else quiet += 0.2;
      total += 0.2;
      if ((spoke && quiet > 2) || total > 60) stop();
    }, 200);
  }
  mics.forEach(m => m.addEventListener('click', () => {
    if (hands) { hands = false; showOn(); clearTimeout(again); stop(); micText('🎤'); say(''); return; }   // click again = OFF
    hands = true; showOn(); start();
  }));

  // read answers aloud (uses the voices that come with Windows)
  addEventListener('sf:reply', e => {
    if (!$('#vSpeak').checked || !window.speechSynthesis) return;
    speechSynthesis.cancel();
    spoken = SFSpeech.shortSpoken(e.detail);                 // v0.33: only the main point is read
    speechSynthesis.speak(new SpeechSynthesisUtterance(spoken));
  });
})();
