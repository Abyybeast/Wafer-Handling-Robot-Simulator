/* Text overlap check for docs/showcase.html, run inside the page (browser console or a headless driver).
   Returns the pairs of text boxes that overlap by more than 1 px in both directions, for the visible tab.
   HTML text is measured per line box (Range.getClientRects), SVG text per <text> element. */
(() => {
  const sec = document.querySelector('main section.on');
  const boxes = [];
  /* clip a box by every ancestor that hides its overflow (scrolling logs, tables); null when fully hidden */
  const clip = (b, el) => {
    let l = b.left, t = b.top, r = b.right, btm = b.bottom;
    for (let e = el.parentElement; e && e !== document.body; e = e.parentElement) {
      const cs = getComputedStyle(e);
      if (cs.overflowX === 'visible' && cs.overflowY === 'visible') continue;
      const c = e.getBoundingClientRect();
      l = Math.max(l, c.left); t = Math.max(t, c.top); r = Math.min(r, c.right); btm = Math.min(btm, c.bottom);
    }
    return r - l > 1 && btm - t > 1 ? { left: l, top: t, right: r, bottom: btm } : null;
  };
  const vis = (el) => { for (let e = el; e && e !== document.body; e = e.parentElement) { const cs = getComputedStyle(e); if (cs.display === 'none' || cs.visibility === 'hidden' || +cs.opacity === 0) return false; } return true; };
  const walk = document.createTreeWalker(sec, NodeFilter.SHOW_TEXT);
  for (let n = walk.nextNode(); n; n = walk.nextNode()) {
    if (!n.textContent.trim()) continue;
    const el = n.parentElement;
    if (el.closest('svg') || el.closest('select') || !vis(el)) continue;
    const r = document.createRange(); r.selectNodeContents(n);
    for (const b0 of r.getClientRects()) { const b = clip(b0, el); if (b) boxes.push({ b, t: n.textContent.trim().slice(0, 40), el }); }
  }
  for (const t of sec.querySelectorAll('svg text')) {
    if (!vis(t) || !t.textContent.trim()) continue;
    const b = clip(t.getBoundingClientRect(), t); if (b) boxes.push({ b, t: t.textContent.trim().slice(0, 40), el: t });
  }
  const out = [];
  for (let i = 0; i < boxes.length; i++) for (let j = i + 1; j < boxes.length; j++) {
    const a = boxes[i].b, c = boxes[j].b;
    const w = Math.min(a.right, c.right) - Math.max(a.left, c.left), h = Math.min(a.bottom, c.bottom) - Math.max(a.top, c.top);
    if (w > 1 && h > 1) out.push(`${boxes[i].t} | ${boxes[j].t} (${w.toFixed(0)} x ${h.toFixed(0)} px)`);
  }
  return { tab: sec.id, boxes: boxes.length, overlaps: out };
})();
