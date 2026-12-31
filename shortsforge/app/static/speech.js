/* speech.js - small rules for talking with Forge: what is a "stop", what is Forge hearing itself, what to read aloud.
   WHY: Forge read whole answers aloud, could not be stopped, and did not listen while it talked.
   HOW: plain functions with no screen code, so the tests can run them. voice.js and index.html use them.
   HOW TO IMPROVE: add stop words in your own language; compare sounds instead of words in isEcho. */
(() => {
  const words = t => String(t || '').toLowerCase().replace(/[^a-z0-9 ]+/g, ' ').split(' ').filter(Boolean);
  // Only a whole sentence counts: "stop" stops the voice, "stop the export" is a command for the app.
  const STOP = /^(?:(?:hey |ok |okay )?(?:forge |jarvis |ultron )?)(?:stop|stop it|stop talking|stop speaking|stop reading|be quiet|quiet|shut up|hush|enough|thats enough|that s enough)(?: please| forge| now)?$/;
  const isStop = t => STOP.test(words(t).join(' '));
  // Echo: most of what was heard is in what Forge is saying right now, so it is the speakers, not you.
  // v0.39: `strict` = the check made right after Forge spoke. The speakers + room make the words come out a little wrong,
  // so a lower share (50 %, at least 3 words) already counts as "this is Forge, not you".
  const isEcho = (heard, spoken, strict) => {
    const h = words(heard), s = new Set(words(spoken));
    if (!h.length || !s.size) return false;
    const share = h.filter(w => s.has(w)).length / h.length;
    return share >= 0.7 || (!!strict && h.length >= 3 && share >= 0.5);
  };
  // Read only the main point: the first line or two sentences. Lists and long details stay on screen.
  const shortSpoken = reply => {
    const clean = String(reply || '').replace(/[*_`#]/g, '').trim();
    const lines = clean.split('\n').map(l => l.trim()).filter(Boolean);
    let out = (lines[0] || '').split(/(?<=[.!?])\s+/).slice(0, 2).join(' ');
    if (out.length > 220) out = out.slice(0, 220).replace(/\s+\S*$/, '');
    return out.length < clean.length ? out + ' The rest is on screen.' : out;
  };
  window.SFSpeech = { isStop, isEcho, shortSpoken };
})();
