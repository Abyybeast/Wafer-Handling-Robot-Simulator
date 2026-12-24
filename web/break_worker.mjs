/* Worker of the tab "Break it yourself": runs the Python code of this repository (wafer_sim, wafer_agent) in the browser with Pyodide.
 * Every file comes from this site (vendor/). No model is called and nothing is sent anywhere. */
import { loadPyodide } from "./vendor/pyodide/pyodide.mjs";

const here = (p) => new URL(p, import.meta.url).href;
const say = (text) => postMessage({ kind: "status", text });
let run = null;

const ready = (async () => {
  say("Loading Python (about 16 MB the first time) ...");
  const py = await loadPyodide({ indexURL: here("./vendor/pyodide/") });
  say("Loading numpy ...");
  await py.loadPackage("numpy", { messageCallback: () => {} });
  say("Loading the simulator ...");
  const zip = await fetch(here("./vendor/wafer_py.zip"));
  if (!zip.ok) throw new Error("vendor/wafer_py.zip: HTTP " + zip.status);
  py.unpackArchive(await zip.arrayBuffer(), "zip");
  run = py.runPython("from wafer_agent.browser import run\nrun");
  postMessage({ kind: "ready", python: py.runPython("import sys, numpy\nsys.version.split()[0] + ', numpy ' + numpy.__version__"), pyodide: py.version });
})();
ready.catch((e) => postMessage({ kind: "failed", text: String((e && e.message) || e) }));

onmessage = async (e) => {
  if (e.data.kind !== "run") return;
  try {
    await ready;
    say("Running your scenario ...");
    const t0 = performance.now();
    const out = run(JSON.stringify(e.data.spec));
    postMessage({ kind: "result", id: e.data.id, out, ms: Math.round(performance.now() - t0) });
  } catch (err) {
    postMessage({ kind: "error", id: e.data.id, text: String((err && err.message) || err) });
  }
};
