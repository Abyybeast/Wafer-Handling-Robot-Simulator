// Records the judge video (at most 2 minutes, YAI FAQ S-28): start page, the guided story of scenario S3 on the replay
// page, the Results tab and the 3D showcase. Every frame is the published page in docs/, driven through its own
// buttons; no caption is added on top, the page text says what happens.
//
// Usage: node tools/record_story.js [out.mp4]
//   default out: presentation-assets/video/export/Wafer_Robot_AI_Agent_story.mp4 (git-ignored)
// Needs Playwright with Google Chrome (require("playwright") or "@playwright/test", e.g. via NODE_PATH) and ffmpeg.
let pw;
try { pw = require("playwright"); } catch (e) { pw = require("@playwright/test"); }
const { execFileSync } = require("child_process");
const fs = require("fs");
const os = require("os");
const path = require("path");

const ROOT = path.resolve(__dirname, "..");
const DOCS = path.join(ROOT, "docs");
const OUT = path.resolve(process.argv[2] || path.join(ROOT, "presentation-assets", "video", "export", "Wafer_Robot_AI_Agent_story.mp4"));
const MAX_S = 120;
const W = 1600, H = 900;
const url = (p) => "file:///" + path.join(DOCS, p).replace(/\\/g, "/");

(async () => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "story-"));
  const browser = await pw.chromium.launch({ channel: "chrome" });
  const ctx = await browser.newContext({ viewport: { width: W, height: H }, recordVideo: { dir: tmp, size: { width: W, height: H } } });
  const t0 = Date.now();
  const page = await ctx.newPage();
  const wait = (s) => page.waitForTimeout(s * 1000);
  const scrollTo = async (sel, s) => {           // smooth scroll so the eye can follow
    const y = await page.$eval(sel, (el) => el.getBoundingClientRect().top + scrollY - 16);
    const from = await page.evaluate(() => scrollY), n = Math.round(s * 30);
    for (let i = 1; i <= n; i++) { await page.evaluate((v) => scrollTo(0, v), from + (y - from) * (1 - Math.cos(Math.PI * i / n)) / 2); await page.waitForTimeout(1000 / 30); }
  };

  // 1. start page: what it is, the numbers, the loop, agent vs fixed rule
  await page.goto(url("index.html"));
  await page.waitForLoadState("load");
  const tStart = (Date.now() - t0) / 1000;
  await wait(6);
  await scrollTo("h2:nth-of-type(1)", 1.2); await wait(6);
  await scrollTo("h2:nth-of-type(2)", 1.2); await wait(5);
  await scrollTo("h2:nth-of-type(3)", 1.2); await wait(7);
  await scrollTo("body", 1.0); await wait(0.6);

  // 2. guided story, seven chapters
  await page.click("a.cta");
  await page.waitForSelector("#st-next");
  const read = [9, 11, 10, 11, 11, 11, 10];        // seconds per chapter, about 3 s of it is the replay moving
  for (let i = 0; i < read.length; i++) {
    if (i) await page.click("#st-next");
    await wait(read[i]);
  }
  await page.click("#st-next");                    // Finish

  // 3. results tab
  await page.click('#tabs button[data-tab="p-res"]'); await wait(5);

  // 4. 3D showcase
  await page.goto(url("showcase.html")); await wait(7);

  const total = (Date.now() - t0) / 1000;
  await ctx.close();
  await browser.close();
  const webm = fs.readdirSync(tmp).find((f) => f.endsWith(".webm"));
  const dur = Math.min(MAX_S, total - tStart);
  fs.mkdirSync(path.dirname(OUT), { recursive: true });
  execFileSync("ffmpeg", ["-y", "-loglevel", "error", "-ss", tStart.toFixed(2), "-i", path.join(tmp, webm), "-t", dur.toFixed(2),
    "-c:v", "libx264", "-preset", "slow", "-crf", "24", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an", OUT]);
  fs.rmSync(tmp, { recursive: true, force: true });
  console.log(`wrote ${OUT} (${(fs.statSync(OUT).size / 1e6).toFixed(1)} MB, ${dur.toFixed(1)} s of ${(total - tStart).toFixed(1)} s recorded)`);
  if (total - tStart > MAX_S) console.log(`WARNING: the walk took longer than ${MAX_S} s; the video is cut at ${MAX_S} s`);
})();
