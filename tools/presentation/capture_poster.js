// Pictures for the poster, taken from the built pages in docs/ (whole elements, never a cut of one).
//   NODE_PATH=<folder with playwright>/node_modules node tools/presentation/capture_poster.js
// Writes presentation-assets/poster/assets/p_*.png. Needs Google Chrome.
const { chromium } = require('playwright');
const path = require('path');
const { pathToFileURL } = require('url');
const ROOT = path.resolve(__dirname, '..', '..');
const OUT = path.join(ROOT, 'presentation-assets', 'poster', 'assets');
const page_ = (f, h) => pathToFileURL(path.join(ROOT, 'docs', f)).href + h;

(async () => {
  const b = await chromium.launch({ channel: 'chrome', args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  const shot = async (file, hash, w, h, sel, name, prep) => {
    const p = await b.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: 3 });
    await p.goto(page_(file, hash)); await p.waitForTimeout(2500);
    if (prep) { await p.evaluate(prep); await p.waitForTimeout(1200); }
    await p.locator(sel).first().screenshot({ path: path.join(OUT, name) });
    console.log(name, await p.locator(sel).first().boundingBox());
    await p.close();
  };
  await Promise.all([shot('agent.html', '#sc=G89&pol=agent&t=65.2', 960, 705, '#viewbox', 'p_replay_view.png'),
  shot('showcase.html', '#overview', 1500, 900, '#stage', 'p_scene.png',
    () => {   // smaller stage and a closer camera, so the tool and its tags fill the picture
      document.querySelectorAll('#views,#toggles').forEach((e) => { e.style.visibility = 'hidden'; });
      const st = document.getElementById('stage'); st.style.width = '640px'; st.style.height = '411px'; st.style.minHeight = '0';
      dispatchEvent(new Event('resize'));
      document.getElementById('gl').dispatchEvent(new WheelEvent('wheel', { deltaY: -190, cancelable: true }));
    })]);
  await b.close();
})();
