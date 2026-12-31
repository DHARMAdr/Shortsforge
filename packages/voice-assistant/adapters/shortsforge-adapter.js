// Host adapter for ShortsForge (plan layer D). The voice package knows NOTHING about clips or editors; this small file is
// the only place that talks to the ShortsForge server. The server (router.py) decides what a command means and what is allowed.
export function shortsforgeAdapter({ token, view = () => 'ask' }) {
  return {
    async handleCommand(command, signal) {
      const res = await fetch('/api/chat', { method: 'POST', signal, headers: { 'Content-Type': 'application/json', 'X-Token': token },
        body: JSON.stringify({ text: command.text, context: { view: view() } }) });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || res.statusText);
      return { text: data.reply || '', shouldSpeak: true };
    },
  };
}
// Sends a recorded sentence (WAV bytes) to Whisper on the PC and returns the words.
export function whisperTranscribe({ token, lang = 'en' }) {
  return async wav => {
    const res = await fetch('/api/voice?lang=' + encodeURIComponent(lang), { method: 'POST', headers: { 'X-Token': token }, body: wav });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || res.statusText);
    return data.text || '';
  };
}
