// Pictures of the replay page and the start page for the deck and the poster: whole panels, enlarged so that they can be read.
//   NODE_PATH=<folder with playwright>/node_modules node tools/presentation/capture_deck.js
// Writes presentation-assets/screenshots/v5_*.png. Needs Google Chrome and the built pages in docs/.
const { chromium } = require('playwright');
const path = require('path');
const { pathToFileURL } = require('url');
const ROOT = path.resolve(__dirname, '..', '..');
const OUT = path.join(ROOT, 'presentation-assets', 'screenshots');
const page_ = (f, h) => pathToFileURL(path.join(ROOT, 'docs', f)).href + h;

(async () => {
  const b = await chromium.launch({ channel: 'chrome' });
  // state: scenario, controller, time and pinned step of the replay page; sel: the element to photograph
  const shot = async (name, file, state, w, h, sel) => {
    const p = await b.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: 2 });
    await p.goto(page_(file, state ? `#sc=${state.sc}&pol=${state.pol}&t=${state.t}` : ''));
    await p.waitForTimeout(700);
    await p.locator(sel).first().screenshot({ path: path.join(OUT, name) });
    const box = await p.locator(sel).first().boundingBox();
    console.log(name, Math.round(box.width), 'x', Math.round(box.height));
    await p.close();
  };
  const W2 = { sc: 'W2', pol: 'agent', t: 221.5 }, W16 = { sc: 'W16', pol: 'agent', t: 137.2 }, W15 = { sc: 'W15', pol: 'agent', t: 200.6 };
  await Promise.all([
    shot('v5_note_W2_side.png', 'agent.html', W2, 1280, 1060, '#side'),
    shot('v5_note_W2_note.png', 'agent.html', W2, 1280, 1060, '#notes'),
    shot('v5_note_W2_loop.png', 'agent.html', W2, 1280, 1060, '#loop'),
    shot('v5_note_W2_view.png', 'agent.html', W2, 1100, 820, '#viewbox'),
    shot('v5_note_W2_page.png', 'agent.html', W2, 1280, 800, '#fig'),
    shot('v5_unsafe_W16_side.png', 'agent.html', W16, 1280, 1060, '#side'),
    shot('v5_unsafe_W15_side.png', 'agent.html', W15, 1280, 1060, '#side'),
  ]);
  const p = await b.newPage({ viewport: { width: 1280, height: 900 }, deviceScaleFactor: 1.5 });
  await p.goto(page_('index.html', '')); await p.waitForTimeout(500);
  await p.screenshot({ path: path.join(OUT, 'v5_start_page.png') });
  await b.close();
})();
