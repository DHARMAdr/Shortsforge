/* layout.js - the Editor workspace: draggable dividers and a timeline that grows with its tracks.

   WHY it exists:
     The editor used to be one long page: a fixed 340 px right panel, no way to give the preview or the
     timeline more room, and the timeline fell below the screen. You asked for a proper workspace.

   HOW it works (plain words):
     - Two dividers are added to the page when it starts:
         .split-h  between the preview and the right panel (drag left / right)
         .split-v  between the preview row and the timeline (drag up / down)
       They work with mouse, finger and keyboard (arrow keys, Home / End); a double click puts them back.
     - Heights are decided by ONE function, fit():
         free        = space in the window not used by the toolbars
         timeline    = what the tracks need (ruler + one row per track), never less than MIN_TL
         preview row = what is left, never less than MIN_TOP
       When you add a track the timeline takes more room (the preview gives some up); when you delete one
       the room goes back to the preview. If the tracks need more than there is, the timeline scrolls inside
       itself, the window never does.
     - If you drag the horizontal divider by hand, your height is kept ("manual"); adding a track still
       makes sure the new track fits.
     - Your choices are remembered in localStorage ("sf.layout"). If the browser refuses storage we just
       carry on with the defaults.
     - The "Lock panels" tick (existing) also locks these dividers.
     - The panel is NOT rebuilt: every existing id, button and handler stays as it was.

   HOW TO IMPROVE:
     - Let the library and toolbars dock to other sides.
     - Remember a different layout per window size.
*/
(() => {
  const $ = s => document.querySelector(s);
  // Settings window: a click on the dark area around it closes it (Escape and the X already do).
  // Settings are saved as they change, so closing never loses anything.
  const settings = $('#settings');
  if (settings) settings.addEventListener('click', e => { if (e.target === settings) settings.close(); });
  const view = $('#view-editor'), emain = $('.emain'), left = $('.eleft'), side = $('.eside'), wrap = $('#eTlWrap');
  if (!view || !emain || !left || !side || !wrap) return;            // an older page: do nothing

  const KEY = 'sf.layout';
  const MIN_TOP = 220, PREFER_TOP = 270, MIN_TL = 90, MIN_SIDE = 220, SIDE_FRACTION = 0.25, TOP_FRACTION = 0.5, KEY_STEP = 16;
  const wide = () => matchMedia('(min-width: 861px)').matches;       // phones keep the stacked page

  let saved = {};
  try { saved = JSON.parse(localStorage.getItem(KEY) || '{}') || {}; } catch (e) { saved = {}; }
  const store = () => { try { localStorage.setItem(KEY, JSON.stringify(saved)); } catch (e) { /* storage may be blocked */ } };
  let tlManual = Number.isFinite(saved.tl) ? saved.tl : null;        // timeline height chosen by hand (px), or null = automatic
  let topManual = Number.isFinite(saved.top) ? saved.top : null;      // v0.39: preview-row height chosen by hand (px), or null = automatic
  let sideW = Number.isFinite(saved.side) ? saved.side : null;       // right panel width chosen by hand (px), or null = default

  // ---- build the two dividers ------------------------------------------------------------------
  const splitH = document.createElement('div');
  splitH.className = 'split-h'; splitH.tabIndex = 0; splitH.setAttribute('role', 'separator'); splitH.setAttribute('aria-orientation', 'vertical');
  splitH.setAttribute('aria-label', 'Resize the right panel. Drag, or use the left and right arrow keys. Double click to reset.');
  left.after(splitH);
  const splitV = document.createElement('div');
  splitV.className = 'split-v'; splitV.tabIndex = 0; splitV.setAttribute('role', 'separator'); splitV.setAttribute('aria-orientation', 'horizontal');
  splitV.setAttribute('aria-label', 'Resize the preview and the timeline. Drag, or use the up and down arrow keys. Double click to reset.');
  emain.after(splitV);

  // "Move a part to another timeline" is rarely used: fold it away so the timeline gets the room.
  const move = $('#eTlMove');
  if (move && !move.closest('details')) {
    const d = document.createElement('details'); d.className = 'moveopt';
    const sum = document.createElement('summary'); sum.textContent = 'Move a part to another timeline';
    move.before(d); d.append(sum, move);
    move.querySelector('.hint') && (move.querySelector('.hint').style.display = 'none');
  }

  // The "Timelines" bar and the "Sequences" bar share one row, so the timeline gets more height.
  const tlBar = $('#eTlBar'), seqBar = $('#eSeqBar');
  if (tlBar && seqBar && !tlBar.parentNode.classList.contains('seqrow')) {
    const row = document.createElement('div'); row.className = 'seqrow';
    tlBar.before(row); row.append(tlBar, seqBar);
    const mo = document.querySelector('details.moveopt'); if (mo) row.append(mo);
  }

  // ---- measuring -----------------------------------------------------------------------------------
  const px = n => Math.round(n) + 'px';
  const visible = el => el.nodeType === 1 && !el.hidden && el.offsetParent !== null && getComputedStyle(el).position !== 'fixed';
  function trackNeed() {                                             // height the track rows want (ruler + rows + new-row zone + scrollbar)
    // v0.29.1 ROOT CAUSE of "phantom track space": this used scrollHeight, which is never smaller than the box that
    // holds it. The box was as tall as the last answer, so the answer could only grow and never shrink. Now we ADD UP
    // the real rows, so N tracks need exactly N track heights and removing a track makes it smaller again.
    const tracks = $('#eTracks');
    if (!tracks) return 0;
    let h = 0;
    for (const el of tracks.children) if (el.classList.contains('ruler') || el.classList.contains('track')) h += el.offsetHeight;
    return h + 14;                                                   // room for the horizontal scrollbar
  }
  function freeSpace() {                                             // window height not used by the other rows
    const cs = getComputedStyle(view), gap = parseFloat(cs.rowGap) || 0;
    const inner = view.clientHeight - parseFloat(cs.paddingTop) - parseFloat(cs.paddingBottom);
    let used = 0, count = 0;
    for (const el of view.children) {
      if (el === emain || el === wrap || !visible(el) || el.tagName === 'DIALOG') continue;
      used += el.offsetHeight + (parseFloat(getComputedStyle(el).marginTop) || 0) + (parseFloat(getComputedStyle(el).marginBottom) || 0); count++;
    }
    return inner - used - gap * (count + 1);                         // + the emain and the timeline rows themselves
  }

  let lastTracks = -1;
  function fit() {
    if (!wide() || view.hidden) { view.style.removeProperty('--top-h'); wrap.classList.remove('fixed'); return; }
    // v0.39: on a small window `free` can be 0 or less. It used to stop here, so the dividers did nothing. Now we keep
    // the smallest sizes and the workspace scrolls instead.
    const free = Math.max(freeSpace(), MIN_TOP + MIN_TL);
    const need = trackNeed();
    const trackCount = document.querySelectorAll('#eHeads .thead').length;
    lastTracks = trackCount;
    // v0.29: the timeline is as tall as its tracks (never compressed, never scrolling inside). The preview row keeps a
    // steady size worked out from the window alone, so adding a track never moves the divider or the player.
    // When tracks + preview are taller than the window, the Editor Workspace (#view-editor) scrolls.
    const maxTl = Math.max(MIN_TL, free - MIN_TOP);
    const baseTl = Math.max(MIN_TL, Math.min(free * 0.38, free - PREFER_TOP));          // the timeline's share when it has few tracks
    const wanted = tlManual !== null ? tlManual : baseTl;                              // a hand-set height is a floor, not a cap
    const tl = Math.max(MIN_TL, wanted, need);                                         // never smaller than the tracks need
    const auto = Math.max(MIN_TOP, free - Math.min(maxTl, Math.max(MIN_TL, wanted)));   // preview row ignores the track count
    const top = topManual !== null ? Math.max(MIN_TOP, topManual) : auto;              // v0.39: a hand-set top height always wins
    view.style.setProperty('--top-h', px(top));
    view.style.setProperty('--tl-h', px(tl));
    wrap.classList.add('fixed');
    // right panel width
    const total = emain.clientWidth - 10;
    const maxSide = Math.max(MIN_SIDE, total * 0.6);
    const w = Math.min(maxSide, Math.max(MIN_SIDE, sideW !== null ? sideW : Math.min(420, Math.max(260, total * SIDE_FRACTION))));
    view.style.setProperty('--side-w', px(w));
    splitH.setAttribute('aria-valuenow', String(Math.round(w))); splitH.setAttribute('aria-valuemin', String(MIN_SIDE)); splitH.setAttribute('aria-valuemax', String(Math.round(maxSide)));
    splitV.setAttribute('aria-valuenow', String(Math.round(tl))); splitV.setAttribute('aria-valuemin', String(MIN_TL)); splitV.setAttribute('aria-valuemax', String(Math.round(maxTl)));
    fitStage();
  }
  function fitStage() {                                              // the preview is as big as its row allows
    const box = $('#eStages'), stage = $('#eStage');
    if (box && stage) stage.style.setProperty('--box', Math.max(60, box.clientHeight - 2) + 'px');
  }

  // ---- dragging ----------------------------------------------------------------------------------------
  const locked = () => !!($('#ePanelLock') && $('#ePanelLock').checked);
  function drag(handle, axis, onMove, onEnd) {
    handle.addEventListener('pointerdown', e => {
      if (locked() || e.button > 0) return;
      e.preventDefault(); handle.setPointerCapture(e.pointerId);
      handle.classList.add('drag'); document.body.classList.add('dragging-split', axis);
      const start = axis === 'h' ? e.clientX : e.clientY;
      const move = ev => onMove((axis === 'h' ? ev.clientX : ev.clientY) - start);
      const up = () => { handle.removeEventListener('pointermove', move); handle.removeEventListener('pointerup', up); handle.removeEventListener('pointercancel', up);
        handle.classList.remove('drag'); document.body.classList.remove('dragging-split', 'h', 'v'); onEnd(); };
      handle.addEventListener('pointermove', move); handle.addEventListener('pointerup', up); handle.addEventListener('pointercancel', up);
      onMove(0);
    });
  }
  let sideStart = 0, tlStart = 0, topStart = 0;
  const currentSide = () => parseFloat(getComputedStyle(view).getPropertyValue('--side-w')) || side.offsetWidth;
  const currentTop = () => parseFloat(getComputedStyle(view).getPropertyValue('--top-h')) || emain.offsetHeight;
  const currentTl = () => parseFloat(getComputedStyle(view).getPropertyValue('--tl-h')) || wrap.offsetHeight;
  splitH.addEventListener('pointerdown', () => { sideStart = currentSide(); });
  splitV.addEventListener('pointerdown', () => { tlStart = currentTl(); topStart = currentTop(); });
  drag(splitH, 'h', dx => { sideW = sideStart - dx; fit(); }, () => { saved.side = sideW; store(); });      // moving right makes the panel narrower
  // v0.39: dragging the line moves BOTH rows: down = preview row taller (and the timeline shorter, as far as its tracks allow).
drag(splitV, 'v', dy => { topManual = Math.max(MIN_TOP, topStart + dy); tlManual = Math.max(MIN_TL, tlStart - dy); fit(); }, () => { saved.top = topManual; saved.tl = tlManual; store(); });

  function key(e, which) {                                           // keyboard: arrows, Home (smallest), End (largest)
    if (locked()) return;
    const h = which === 'h';
    const less = h ? 'ArrowRight' : 'ArrowDown', more = h ? 'ArrowLeft' : 'ArrowUp';   // bigger panel = divider moves left / up
    if (![less, more, 'Home', 'End'].includes(e.key)) return;
    e.preventDefault();
    const now = h ? currentSide() : currentTl();
    const next = e.key === more ? now + KEY_STEP : e.key === less ? now - KEY_STEP : e.key === 'Home' ? 0 : 99999;
    if (h) { sideW = next; saved.side = sideW; } else { const d = next - now; topManual = Math.max(MIN_TOP, currentTop() - d); tlManual = Math.max(MIN_TL, next); saved.top = topManual; saved.tl = tlManual; }
    store(); fit();
  }
  splitH.addEventListener('keydown', e => key(e, 'h'));
  splitV.addEventListener('keydown', e => key(e, 'v'));
  splitH.addEventListener('dblclick', () => { sideW = null; delete saved.side; store(); fit(); });
  splitV.addEventListener('dblclick', () => { tlManual = null; topManual = null; delete saved.tl; delete saved.top; store(); fit(); });

  // The "Reset layout" button of the old panel system also resets the dividers.
  const reset = $('#ePanelReset'); reset && reset.addEventListener('click', () => { sideW = null; tlManual = null; topManual = null; saved = {}; store(); fit(); });

  // ---- keep it fitted -----------------------------------------------------------------------------------------
  let queued = 0;
  const later = () => { cancelAnimationFrame(queued); queued = requestAnimationFrame(fit); };
  new MutationObserver(later).observe($('#eHeads'), { childList: true, subtree: false });   // a track was added or removed
  new MutationObserver(later).observe(view, { attributes: true, attributeFilter: ['hidden'] });   // the Editor was opened
  if (window.ResizeObserver) {
    const ro = new ResizeObserver(later);
    ro.observe(view); ro.observe($('#eStages'));
    // toolbars may wrap to more rows when the window gets narrower: measure again
    for (const el of view.children) if (el !== emain && el !== wrap && el.tagName !== 'DIALOG') ro.observe(el);
  }
  addEventListener('resize', later);
  window.SF = window.SF || {}; window.SF.layoutFit = fit;
  later();

  // ---- v0.28: the Library can be folded away so short windows keep a bigger preview ----------------------------
  // WHY: on a 768px-high window the Library strip took about 100px that the preview needed.
  // HOW: a small chevron button at the end of the tab row hides / shows the thumbnails; the choice is saved (sf.libfold).
  //      With no saved choice it starts folded on windows shorter than 820px. Clicking any tab opens it again.
  // HOW TO IMPROVE: fold it automatically while the pointer is over the timeline.
  (function libFold() {
    const lib = document.getElementById('eLib'), tabs = lib && lib.querySelector('.libtabs');
    if (!tabs || tabs.querySelector('.libfold')) return;
    let stored = null; try { stored = JSON.parse(localStorage.getItem('sf.libfold')); } catch (e) { /* storage blocked: fine */ }
    const b = document.createElement('button'); b.type = 'button'; b.className = 'quiet libfold'; b.style.marginLeft = 'auto';
    const apply = (fold, save) => {
      lib.classList.toggle('folded', fold); b.setAttribute('aria-expanded', String(!fold));
      b.textContent = fold ? '\u25BE Library' : '\u25B4 Hide'; b.title = fold ? 'Show the Library' : 'Hide the Library (more room for the preview)';
      if (save) { try { localStorage.setItem('sf.libfold', JSON.stringify(fold)); } catch (e) { /* ignore */ } }
      if (window.SF && SF.layoutFit) SF.layoutFit();
    };
    b.addEventListener('click', () => apply(!lib.classList.contains('folded'), true));
    tabs.addEventListener('click', e => { if (e.target.closest('[data-lib]') && lib.classList.contains('folded')) apply(false, true); });
    tabs.append(b);
    apply(stored === null ? innerHeight < 820 : !!stored, false);
  })();

  // ---- v0.29: temporary names for the scroll areas -----------------------------------------------------
  // WHY: with two levels of scrolling you should be able to tell which one the mouse is over.
  // HOW: hovering a scroll area for ~1.5 s shows its name in a small label that fades out by itself after ~2 s.
  // HOW TO IMPROVE: let people switch the labels off in Settings.
  (function scrollNames() {
    const AREAS = [['#eScroll', 'Timeline Horizontal Scroll'], ['.eside', 'Properties Panel Scroll'], ['#view-editor', 'Editor Workspace Scroll']];
    const tip = document.createElement('div');
    tip.setAttribute('aria-hidden', 'true');
    tip.style.cssText = 'position:fixed;z-index:95;pointer-events:none;padding:3px 8px;border-radius:6px;font-size:12px;background:var(--panel);color:var(--ink);border:1px solid var(--rule);opacity:0;transition:opacity .4s;';
    document.body.append(tip);
    let timer = null, current = null;
    const pick = t => { for (const [sel, name] of AREAS) if (t.closest && t.closest(sel)) return name; return null; };   // the innermost area wins (list is inner to outer)
    document.addEventListener('pointermove', e => {
      const name = view.hidden ? null : pick(e.target);
      if (name === current) { tip.style.left = Math.min(innerWidth - 210, e.clientX + 14) + 'px'; tip.style.top = (e.clientY + 18) + 'px'; return; }
      current = name; clearTimeout(timer); tip.style.opacity = '0';
      if (!name) return;
      timer = setTimeout(() => { tip.textContent = name; tip.style.left = Math.min(innerWidth - 210, e.clientX + 14) + 'px'; tip.style.top = (e.clientY + 18) + 'px'; tip.style.opacity = '1';
        timer = setTimeout(() => { tip.style.opacity = '0'; }, 2000); }, 1500);
    }, { passive: true });
  })();
})();
