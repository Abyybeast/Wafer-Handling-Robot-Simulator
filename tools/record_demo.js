// Records the demo video of the simulator page with Playwright, then encodes MP4 and the README GIF with ffmpeg.
// Usage: node tools/record_demo.js   (needs playwright + chromium and ffmpeg)
const { chromium } = require("playwright");
const { execFileSync } = require("child_process");
const fs = require("fs");
const path = require("path");
const ROOT = path.resolve(__dirname, "..");
const OUT = path.join(ROOT, "docs");
const TMP = fs.mkdtempSync(path.join(require("os").tmpdir(), "demo-"));

(async () => {
  const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  const ctx = await browser.newContext({ viewport: { width: 1600, height: 900 }, recordVideo: { dir: TMP, size: { width: 1600, height: 900 } } });
  const page = await ctx.newPage();
  await page.goto("file://" + path.join(OUT, "index.html"));
  await page.addStyleTag({ content: "#cap{position:fixed;left:50%;bottom:34px;transform:translateX(-50%);background:rgba(20,20,20,.82);color:#fff;font:600 17px Segoe UI,Arial;padding:7px 14px;border-radius:4px;z-index:99;max-width:90%;text-align:center}" });
  const cap = (t) => page.evaluate((t) => { let c = document.getElementById("cap"); if (!c) { c = document.createElement("div"); c.id = "cap"; document.body.append(c); } c.textContent = t; c.style.display = t ? "block" : "none"; }, t);
  const wait = (s) => page.waitForTimeout(s * 1000);
  const seq = async (name) => { await page.selectOption("#seq", name); await page.click("#seqrun"); };
  const t0 = Date.now();
  const marks = {};

  // 1. normal production run
  await cap("300 mm vacuum cluster tool: 2-link transfer robot, 3 process modules, 2 load locks");
  await page.selectOption("#speed", "10");
  await page.click("#run");
  await wait(7);
  await cap("S-curve moves; live plots: wafer acceleration vs mu g, joint angles, placement error, Gantt chart");
  await wait(7);
  // 2. 3D view
  await page.selectOption("#viewsel", "3d");
  await cap("3D view of the FreeCAD model (WebGL, orthographic like MATLAB view(3)); drag to rotate");
  const box = await page.locator("#view3d_ov").boundingBox();
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await page.mouse.down();
  for (let i = 0; i < 40; i++) { await page.mouse.move(box.x + box.width / 2 + i * 6, box.y + box.height / 2 - i * 1.2); await wait(0.05); }
  await page.mouse.up();
  await wait(5);
  await page.click('#view3dbar button[data-v="iso"]');
  await page.selectOption("#viewsel", "top");
  // 3. pad wear, dual arm: wafer lost
  marks.gifStart = (Date.now() - t0) / 1000;
  await cap("Fault: worn pads (mu 0.30 to 0.18) on a dual-arm robot");
  await page.selectOption("#speed", "5");
  await seq("Pad wear: mu 0.30 to 0.18, dual-arm (wafer loss)");
  await page.selectOption("#mag", "1");
  await wait(9);
  await cap("Centripetal + tangential acceleration exceeds mu g on the 180 deg swap: wafer slides off the pads, robot stops");
  await wait(6);
  marks.gifEnd = (Date.now() - t0) / 1000;
  // 4. mis-teach then re-teach
  await cap("Fault: PM2 taught 0.30 mm off; AWC cannot see it; re-teach at t = 200 s");
  await page.selectOption("#speed", "30");
  await seq("Mis-teach PM2 (+0.30, -0.15 mm), re-teach at t = 200 s");
  await wait(11);
  // 5. pad wear with AWC
  await cap("Fault: slip from pad wear (mu 0.30 to 0.22); AWC hides it at the PMs, the load-lock slots show it");
  await seq("Pad wear: mu 0.30 to 0.22 at t = 60 s, replace pad at t = 240 s");
  await page.selectOption("#mag", "100");
  await wait(10);
  await page.selectOption("#mag", "1");
  // 6. studies
  await cap("Motion & slip study: S-curve vs trapezoid, move time vs slip risk, residual vibration vs jerk");
  await page.click('#tabs button[data-tab="p-mot"]');
  await wait(7);
  await cap("Throughput study: WPH vs a_max (single vs dual arm, slip-aware planner), WPH vs process time, Gantt");
  await page.click('#tabs button[data-tab="p-thr"]');
  await wait(8);
  await cap("Fault case studies: symptom, root cause, fix, verification");
  await page.click('#tabs button[data-tab="p-flt"]');
  await wait(4);
  for (const i of ["2", "3"]) { await page.selectOption("#flt-case", i); await wait(3.5); }
  await cap("CAD & FE: FreeCAD assembly, design table with sources, interference checks, CalculiX results, drawings");
  await page.click('#tabs button[data-tab="p-cad"]');
  await wait(2);
  const cb = await page.locator("#cad-ov").boundingBox();
  await page.mouse.move(cb.x + cb.width / 2, cb.y + cb.height / 2); await page.mouse.down();
  for (let i = 0; i < 50; i++) { await page.mouse.move(cb.x + cb.width / 2 - i * 5, cb.y + cb.height / 2 + i * 0.8); await wait(0.04); }
  await page.mouse.up();
  await wait(2);
  for (const top of [1800, 3600, 5600]) { await page.evaluate((t) => document.getElementById("cad-info").scrollTo({ top: t, behavior: "smooth" }), top); await wait(2.2); }
  await cap("Technical report generated live: summary, configuration with sources, methods, verification");
  await page.click('#tabs button[data-tab="p-rep"]');
  await wait(6);
  await page.evaluate(() => document.getElementById("report").scrollTo({ top: 1700, behavior: "smooth" }));
  await wait(5);
  await cap("github.com/abyybeast/wafer-handling-robot-simulator");
  await wait(3);
  const video = page.video();
  await ctx.close();
  await browser.close();
  const webm = await video.path();
  const mp4 = path.join(OUT, "demo.mp4"), gif = path.join(OUT, "demo.gif");
  execFileSync("ffmpeg", ["-y", "-loglevel", "error", "-i", webm, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "26", "-preset", "slow", "-movflags", "+faststart", mp4]);
  const ss = String(Math.max(0, marks.gifStart - 0.2)), dur = String(Math.min(16, marks.gifEnd - marks.gifStart));
  const pal = path.join(TMP, "pal.png");
  const vf = "fps=10,scale=1000:-1:flags=lanczos";
  execFileSync("ffmpeg", ["-y", "-loglevel", "error", "-ss", ss, "-t", dur, "-i", webm, "-vf", vf + ",palettegen=max_colors=128:stats_mode=diff", pal]);
  execFileSync("ffmpeg", ["-y", "-loglevel", "error", "-ss", ss, "-t", dur, "-i", webm, "-i", pal, "-lavfi", vf + " [x]; [x][1:v] paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle", gif]);
  console.log("video", ((Date.now() - t0) / 1000).toFixed(1), "s; wrote", mp4, (fs.statSync(mp4).size / 1e6).toFixed(1), "MB;", gif, (fs.statSync(gif).size / 1e6).toFixed(1), "MB");
})();
