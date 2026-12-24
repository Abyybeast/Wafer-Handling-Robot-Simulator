// Box check for the deck: content that spills out of a card, panel, figure or table cell, blocks of a slide that overlap, and blocks past the
// working area of the slide. The text checker of the pitch-deck-builder skill measures text only and misses these.
//   NODE_PATH=<folder with playwright>/node_modules node tools/presentation/check_deck_boxes.js [<path to deck.html>]
// Prints one line per slide and ends with code 2 when it finds something. Needs Google Chrome.
const { chromium } = require('playwright');
const path = require('path');
const { pathToFileURL } = require('url');
const DECK = process.argv[2] || path.resolve(__dirname, '..', '..', 'presentation-assets', 'deck', 'deck.html');

(async () => {
  const b = await chromium.launch({ channel: 'chrome' });
  const p = await b.newPage({ viewport: { width: 1920, height: 1080 } });
  await p.goto(pathToFileURL(DECK).href); await p.waitForTimeout(1500);
  const out = await p.evaluate(() => {
    const res = [];
    for (const sec of document.querySelectorAll('section')) {
      const s = sec.getBoundingClientRect(), id = sec.id, found = [];
      const ext = el => {                       // the area an element really covers: its own box and the text and pictures inside it
        let r = el.getBoundingClientRect(), x0 = r.left, y0 = r.top, x1 = r.right, y1 = r.bottom;
        for (const c of el.querySelectorAll('*')) { const q = c.getBoundingClientRect(); if (!q.width || !q.height) continue;
          if (getComputedStyle(el).overflow === 'hidden') continue;
          x0 = Math.min(x0, q.left); y0 = Math.min(y0, q.top); x1 = Math.max(x1, q.right); y1 = Math.max(y1, q.bottom); }
        return { x0: x0 - s.left, y0: y0 - s.top, x1: x1 - s.left, y1: y1 - s.top };
      };
      for (const el of sec.querySelectorAll('.card, .panel, .fig, td, th')) {
        if (el.scrollHeight > el.clientHeight + 1 || el.scrollWidth > el.clientWidth + 1) found.push(`spill in <${el.tagName.toLowerCase()} class="${el.className}"> ${el.scrollWidth}x${el.scrollHeight} in ${el.clientWidth}x${el.clientHeight}: ${el.textContent.trim().slice(0, 50)}`);
        const r = el.getBoundingClientRect();
        for (const c of el.children) { const q = c.getBoundingClientRect(); if (q.height && (q.bottom > r.bottom + 1 || q.right > r.right + 1 || q.top < r.top - 1)) found.push(`child past its box in "${el.textContent.trim().slice(0, 40)}": ${c.textContent.trim().slice(0, 40)}`); }
      }
      const main = sec.querySelector('.main');
      if (main) {
        const kids = [...main.children].filter(k => k.tagName.toLowerCase() !== 'svg' && !k.matches('[data-over]'));
        const boxes = kids.map(k => [k, ext(k)]);
        for (const [k, r] of boxes) if (r.y1 > 990.5 || r.x1 > 1824.5 || r.x0 < 95.5 || r.y0 < 249.5) found.push(`past the working area (${r.x0.toFixed(0)},${r.y0.toFixed(0)})-(${r.x1.toFixed(0)},${r.y1.toFixed(0)}): ${k.textContent.trim().slice(0, 50)}`);
        for (let i = 0; i < boxes.length; i++) for (let j = i + 1; j < boxes.length; j++) {
          const a = boxes[i][1], c = boxes[j][1];
          const w = Math.min(a.x1, c.x1) - Math.max(a.x0, c.x0), h = Math.min(a.y1, c.y1) - Math.max(a.y0, c.y0);
          if (w > 2 && h > 2) found.push(`overlap ${w.toFixed(0)}x${h.toFixed(0)}: "${boxes[i][0].textContent.trim().slice(0, 36)}" and "${boxes[j][0].textContent.trim().slice(0, 36)}"`);
        }
      }
      res.push([id, found]);
    }
    return res;
  });
  let n = 0;
  for (const [id, f] of out) { console.log(id + ': ' + (f.length ? '' : 'ok')); for (const x of f) { console.log('   ' + x); n++; } }
  console.log(n + ' finding(s)');
  await b.close();
  process.exit(n ? 2 : 0);
})();
