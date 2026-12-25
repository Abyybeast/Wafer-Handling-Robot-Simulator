// Renders the frames of the judge video. Called by make_video.py:
//   node frames.js <timeline.json> <out dir> <fps> <worker k> <workers n>       every n-th frame, starting at k
//   node frames.js <timeline.json> <out dir> at 12.5,40                         only the frames at these seconds (preview)
let pw;
try { pw = require("playwright"); } catch (e) { pw = require("@playwright/test"); }
const fs = require("fs"), path = require("path"), { pathToFileURL } = require("url");
const ROOT = path.resolve(__dirname, "..", ".."), [tl, out, fps, k, n] = process.argv.slice(2);
const read = (p) => fs.readFileSync(path.join(ROOT, p), "utf8"), run = (p) => JSON.parse(read("results/v4/" + p));
const uri = (p, m) => `data:image/${m};base64,` + fs.readFileSync(path.join(ROOT, p)).toString("base64");

(async () => {
  const timeline = JSON.parse(fs.readFileSync(tl, "utf8"));
  const num = JSON.parse(fs.readFileSync(path.join(out, "numbers.json"), "utf8"));   // wafer_agent/v7_report.py, picked by make_video.py
  const v7 = (sc) => run(`notes3_v7_r1/runs/${sc}_agent.json`), t7 = (sc) => run(`notes7_v7_r1/runs/${sc}_agent.json`), first = (r) => r.scenario.notes[0].text;
  const data = { timeline, hero: uri("presentation-assets/renders/cad_hero_1920x1080.png", "png"), qr: uri("presentation-assets/poster/assets/qr_demo.png", "png"),
    runs: { K29: v7("K29"), KW: run("notes3_plan_keyword7/runs/K29_plan_rule7.json"), K39: v7("K39"), T14: t7("T14") },
    quotes: [first(v7("K7")), first(t7("T22")), first(t7("T32"))], score: num.notes, faults: num.faults };          // English, Mandarin, Tamil
  const b = await pw.chromium.launch({ channel: "chrome" });
  const p = await b.newPage({ viewport: { width: 1920, height: 1080 } });
  p.on("pageerror", (e) => { console.error("page error:", e.message); process.exitCode = 1; });
  await p.goto(pathToFileURL(path.join(__dirname, "stage.html")).href);
  const info = await p.evaluate((d) => window.setup(d), data);
  const last = timeline[timeline.length - 1], total = last.start + last.dur;
  const spill = () => p.evaluate(() => [...document.querySelectorAll(".card, #cap, #top, .row .l, .os")].filter((e) => (!e.matches(".os") && e.scrollHeight > e.clientHeight + 2) || e.scrollWidth > e.clientWidth + 2 || e.getBoundingClientRect().right > 1921).map((e) => e.textContent.slice(0, 50)));
  const shot = async (v, name) => { await p.evaluate((x) => window.frame(x), v); 
    for (let k = 1; ; k++) try { return await p.screenshot({ path: path.join(out, name), type: "jpeg", quality: 93 }); }      // Chrome now and then refuses a capture under load; the picture stays the same
      catch (e) { if (k === 5) throw e; await p.waitForTimeout(400 * k); } };
  if (fps === "at") for (const v of k.split(",")) {
    await shot(+v, `at_${(+v).toFixed(1).padStart(5, "0")}.jpg`);
    const bad = await spill(); if (bad.length) { console.error(`text does not fit at ${v} s:`, bad); process.exitCode = 1; }
  }
  else for (let i = +k; i < Math.round(total * +fps); i += +n) await shot(i / +fps, `f${String(i).padStart(5, "0")}.jpg`);
  if (fps === "at" || k === "0") console.log(JSON.stringify({ total, ...info, score: data.score, faults: data.faults }));
  await b.close();
})();
