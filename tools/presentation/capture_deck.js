// Pictures of the replay page and the start page for the deck and the poster: whole panels, enlarged so that they can be read.
//   NODE_PATH=<folder with playwright>/node_modules node tools/presentation/capture_deck.js
// Writes presentation-assets/screenshots/v7_*.png (the recordings on the pages are those of agent version 7). Needs Google Chrome and the built pages in docs/.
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
  const K29 = { sc: 'K29', pol: 'agent', t: 83 }, G89 = { sc: 'G89', pol: 'agent', t: 65.2 };      // K29: the AI reads the second note; G89: the blade is in the beams
  await Promise.all([
    shot('v7_note_K29_side.png', 'agent.html', K29, 1280, 1060, '#side'),
    shot('v7_note_K29_note.png', 'agent.html', K29, 1280, 1060, '#notes'),
    shot('v7_note_K29_loop.png', 'agent.html', K29, 1280, 1060, '#loop'),
    shot('v7_note_K29_view.png', 'agent.html', K29, 1100, 820, '#viewbox'),
    shot('v7_note_K29_page.png', 'agent.html', K29, 1280, 800, '#fig'),
    shot('v7_beams_G89_view.png', 'agent.html', G89, 1100, 820, '#viewbox'),
    shot('v7_beams_G89_side.png', 'agent.html', G89, 1280, 1060, '#side'),
  ]);
  const p = await b.newPage({ viewport: { width: 1360, height: 978 }, deviceScaleFactor: 1.5 });
  await p.goto(page_('index.html', '')); await p.evaluate(() => StartDemo.at(130)); await p.waitForTimeout(300);      // lot clock 130 s: the order is broken on the left and kept on the right
  await p.screenshot({ path: path.join(OUT, 'v7_start_page.png') });
  await b.close();
})();
