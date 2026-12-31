// createVoiceButton - the visible microphone. It only SHOWS the controller state and forwards clicks (plan layer A).
// The look is in voice-assistant.css and is driven by the data-vstate attribute and the CSS variable --lvl (real mic level).
import { LABELS } from './states.js';

const MIC = '<svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true"><path fill="currentColor" d="M12 14a3 3 0 0 0 3-3V6a3 3 0 0 0-6 0v5a3 3 0 0 0 3 3zm5-3a5 5 0 0 1-10 0H5a7 7 0 0 0 6 6.9V21h2v-3.1A7 7 0 0 0 19 11z"/></svg>';

export function createVoiceButton(controller, { position = 'bottom-right', size = 'medium', showStatus = true, draggable = true, parent = document.body } = {}) {
  const root = document.createElement('div');
  root.className = 'va-root'; root.dataset.pos = position; root.dataset.size = size;
  root.innerHTML = '<button type="button" class="va-btn" data-vstate="off" aria-pressed="false">' + MIC +
    '<span class="va-rings" aria-hidden="true"></span><span class="va-bars" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i></span></button>' +
    '<div class="va-status" role="status" aria-live="polite"></div>';
  const btn = root.querySelector('.va-btn'), status = root.querySelector('.va-status');
  const paint = snap => {
    btn.dataset.vstate = snap.state;
    btn.setAttribute('aria-label', LABELS[snap.state]); btn.setAttribute('aria-pressed', String(snap.state !== 'off'));
    btn.style.setProperty('--lvl', snap.audioLevel.toFixed(2));            // the real microphone level drives rings and bars
    if (showStatus) status.textContent = snap.error ? LABELS.error + ': ' + snap.error : (snap.state === 'listening' && snap.transcript ? snap.transcript : LABELS[snap.state]);
  };
  const off = controller.subscribe(paint);
  let dragged = false;
  btn.addEventListener('click', () => { if (dragged) { dragged = false; return; } controller.toggle(); });
  document.addEventListener('keydown', e => { if (e.key === 'Escape') controller.interrupt(); });
  if (draggable) {                                                             // drag with the pointer, stay inside the screen
    let sx = 0, sy = 0, ox = 0, oy = 0, down = false;
    btn.addEventListener('pointerdown', e => { down = true; sx = e.clientX; sy = e.clientY; const r = root.getBoundingClientRect(); ox = r.left; oy = r.top; btn.setPointerCapture(e.pointerId); });
    btn.addEventListener('pointermove', e => {
      if (!down) return;
      if (Math.abs(e.clientX - sx) + Math.abs(e.clientY - sy) > 6) dragged = true;
      if (!dragged) return;
      const x = Math.min(innerWidth - 48, Math.max(0, ox + e.clientX - sx)), y = Math.min(innerHeight - 48, Math.max(0, oy + e.clientY - sy));
      root.style.left = x + 'px'; root.style.top = y + 'px'; root.style.right = root.style.bottom = 'auto';
    });
    btn.addEventListener('pointerup', () => { down = false; setTimeout(() => { dragged = false; }, 0); });
  }
  parent.appendChild(root);
  return { root, button: btn, destroy() { off(); root.remove(); } };
}
