// Pictures for the start page, taken from the built pages with headless Chrome:
//   web/thumbs/story.jpg, play.jpg, break.jpg, tool.jpg   the cards under "Try it" (tools/build_start.py puts them into docs/index.html)
//   docs/preview.jpg                                      the picture a chat or mail program shows for a link to the start page
//
//   node tools/presentation/capture_start.js            all pictures (needs @playwright/test on NODE_PATH, Google Chrome and Pillow)
// Order: build docs/agent.html and docs/showcase.html, run this for the cards, build docs/index.html, run it again with "preview".
const { chromium } = require("@playwright/test");
const { execFileSync } = require("child_process");
const fs = require("fs"), http = require("http"), path = require("path"), os = require("os");
const ROOT = path.resolve(__dirname, "../.."), DOCS = path.join(ROOT, "docs");
// "Break it yourself" loads Python into the browser and needs a web server
const TYPE = { ".html": "text/html", ".js": "text/javascript", ".mjs": "text/javascript", ".wasm": "application/wasm", ".json": "application/json" };
const server = http.createServer((q, a) => {
  const f = path.join(DOCS, path.normalize(decodeURIComponent(q.url.split("?")[0])));
  if (!f.startsWith(DOCS) || !fs.existsSync(f) || !fs.statSync(f).isFile()) { a.writeHead(404); return a.end(); }
  a.writeHead(200, { "Content-Type": TYPE[path.extname(f)] || "application/octet-stream" }); fs.createReadStream(f).pipe(a);
});
const only = process.argv[2];
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "start-"));
const small = (src, dst, w, h) => execFileSync("python", ["-c", "import sys\nfrom PIL import Image\ns,d,w,h=sys.argv[1:]\nImage.open(s).convert('RGB').resize((int(w),int(h)),Image.LANCZOS).save(d,quality=82,optimize=True,progressive=True)", src, dst, String(w), String(h)]);

(async () => {
  await new Promise((ok) => server.listen(0, "127.0.0.1", ok));
  const page = (p) => `http://127.0.0.1:${server.address().port}/${p}`;
  const b = await chromium.launch({ channel: "chrome", args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"] });
  const shot = async (name, url, prepare, dst, w = 640, h = 400, view = { width: 1000, height: 625 }) => {
    const p = await b.newPage({ viewport: view, deviceScaleFactor: 1.5 });
    await p.goto(page(url), { waitUntil: "load", timeout: 90000 });
    await prepare(p);
    const raw = path.join(tmp, name + ".png");
    await p.screenshot({ path: raw });
    small(raw, path.join(ROOT, dst), w, h);
    console.log("wrote", dst, Math.round(fs.statSync(path.join(ROOT, dst)).size / 1024), "kB");
    await p.close();
  };
  fs.mkdirSync(path.join(ROOT, "web/thumbs"), { recursive: true });
  if (only !== "preview") await Promise.all([
    shot("story", "agent.html#story", async (p) => { for (let i = 0; i < 2; i++) await p.click("#st-next"); await p.waitForTimeout(3600); }, "web/thumbs/story.jpg"),
    shot("play", "agent.html#play", (p) => p.waitForTimeout(1200), "web/thumbs/play.jpg"),
    shot("break", "agent.html#break", async (p) => { await p.click('#p-break button[data-p="1"]'); await p.click("#bk-go"); await p.waitForFunction(() => /finish|done|ran/i.test(document.getElementById("bk-out").innerText) && !document.getElementById("bk-go").disabled, null, { timeout: 90000 }); await p.waitForTimeout(500); }, "web/thumbs/break.jpg"),
    shot("tool", "showcase.html?route=walkthrough-step-6", async (p) => { await p.waitForTimeout(2500); await p.evaluate(() => document.getElementById("stage").scrollIntoView()); await p.waitForTimeout(500); }, "web/thumbs/tool.jpg", 640, 400, { width: 1120, height: 700 }),
  ]);
  if (only !== "cards") await shot("preview", "index.html", (p) => p.evaluate(() => { StartDemo.at(130); document.querySelector(".sitenav").remove(); }), "docs/preview.jpg", 1200, 630, { width: 1300, height: 683 });
  await b.close(); server.close();
  fs.rmSync(tmp, { recursive: true });
})();
