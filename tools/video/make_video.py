"""Makes the judge video (at most 2 minutes, YAI FAQ S-28) from recorded runs: voice, frames, sound, MP4.

  python tools/video/make_video.py                      full video -> presentation-assets/video/export/ (git-ignored)
  python tools/video/make_video.py --at 12,40           only the frames at these seconds, to look at (in the work folder)
  python tools/video/make_video.py --no-voice           captions and quiet cue sounds only

The narration is in script.json. The voice is Kokoro-82M v0.19 (Apache 2.0), run on this computer through sherpa-onnx; set
KOKORO_DIR to its folder (model.onnx, voices.bin, tokens.txt, espeak-ng-data). Nothing is sent to an online service. The captions
say the same as the voice, so the video also works without sound. Needs Node with Playwright (NODE_PATH), Google Chrome and ffmpeg.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from wafer_agent.v7_report import numbers7  # noqa: E402

OUT = ROOT / "presentation-assets" / "video" / "export" / "Wafer_Robot_AI_Agent_story.mp4"
RATE, FPS, MAX_S = 48000, 30, 120
LEAD, GAP = 0.25, 0.75                       # silence before and after each spoken scene, seconds
EXTRA = {"note": 1.0, "correct": 1.6, "understood": 0.6, "plan": 0.8, "compare": 0.9, "language": 0.8, "unsafe": 0.8, "refuse": 1.2, "recheck": 0.6, "results": 0.7, "end": 2.6}   # time to read or watch
VOICE = 1                                    # af_bella


def speak(scenes, work: Path):
    """One wav per scene, made once and kept in the work folder while the text stays the same."""
    import sherpa_onnx as so
    d = os.environ.get("KOKORO_DIR", "")
    if not (Path(d) / "model.onnx").exists():
        sys.exit("set KOKORO_DIR to the folder of the Kokoro voice model, or use --no-voice")
    todo = [s for s in scenes if not (work / f"{s['id']}.wav").exists() or (work / f"{s['id']}.txt").read_text(encoding="utf-8") != s.get("say", s["caption"])]
    if todo:
        m = so.OfflineTtsKokoroModelConfig(model=f"{d}/model.onnx", voices=f"{d}/voices.bin", tokens=f"{d}/tokens.txt", data_dir=f"{d}/espeak-ng-data")
        tts = so.OfflineTts(so.OfflineTtsConfig(model=so.OfflineTtsModelConfig(kokoro=m, num_threads=6)))
        for s in todo:
            text = s.get("say", s["caption"])
            a = tts.generate(text, sid=VOICE, speed=1.0)
            sf.write(work / f"{s['id']}.wav", np.asarray(a.samples), a.sample_rate)
            (work / f"{s['id']}.txt").write_text(text, encoding="utf-8")


def resample(x, rate):
    return np.interp(np.arange(int(len(x) * RATE / rate)) * rate / RATE, np.arange(len(x)), x)


def cue(freq, dur, vol):
    t = np.arange(int(dur * RATE)) / RATE
    return vol * np.sin(2 * np.pi * freq * t) * np.exp(-t * 7 / dur) * np.minimum(1, t * 200)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--at"); ap.add_argument("--no-voice", action="store_true")
    ap.add_argument("--work", type=Path, default=Path(tempfile.gettempdir()) / "wafer_video"); ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    a.work.mkdir(parents=True, exist_ok=True)
    scenes = json.loads((HERE / "script.json").read_text(encoding="utf-8"))["scenes"]
    if not a.no_voice:
        speak(scenes, a.work)
    t, tl, clips = 0.0, [], []
    for s in scenes:
        if a.no_voice:
            x = np.zeros(int(RATE * max(2.5, len(s["caption"]) / 17)))
        else:
            x, r = sf.read(a.work / f"{s['id']}.wav"); x = resample(x, r)
        dur = LEAD + len(x) / RATE + GAP + EXTRA.get(s["id"], 0)
        tl.append({"id": s["id"], "caption": s["caption"], "start": round(t, 3), "dur": round(dur, 3)})
        clips.append((t + LEAD, x)); t += dur
    if t > MAX_S:
        sys.exit(f"the video would be {t:.1f} s long, the limit is {MAX_S} s")
    n = numbers7()                           # version 7: notes in four languages (first run) and the harder faults as counted on 2026-12-24
    t7, f7 = n["t"], n["faults"]["faults7"]
    num = {"notes": {"v7": t7["v7"]["ok"], "keyword_en": t7["plan_keyword7_en"]["ok"], "planner": t7["plan_rule7"]["ok"], "runs": [r["ok"] for r in n["t_runs"]]},
           "faults": {"v7": n["first"]["c"], "v6": f7["plan_rule"]["ok"], "smart": f7["smart_rule"]["ok"]}}
    said = {s["id"]: s["caption"] for s in scenes}
    for sid, parts in (("results", (f"all {num['notes']['v7']} right", f"got {num['notes']['keyword_en']}", "three runs out of three")), ("faults", (f"got {num['faults']['v7']} right", f"rule {num['faults']['smart']}"))):
        if any(x not in said[sid] for x in parts) or (sid == "results" and set(num["notes"]["runs"]) != {num["notes"]["v7"]}):
            sys.exit(f"the caption of scene {sid} does not match the results: {parts}")
    (a.work / "numbers.json").write_text(json.dumps(num), encoding="utf-8")
    tlp = a.work / "timeline.json"
    tlp.write_text(json.dumps(tl, indent=1), encoding="utf-8")
    node = ["node", str(HERE / "frames.js"), str(tlp), str(a.work)]
    if a.at:
        subprocess.run([*node, "at", a.at], check=True)
        print(json.dumps([[s["id"], s["start"], s["dur"]] for s in tl]))
        return
    for f in a.work.glob("f*.jpg"):
        f.unlink()
    ps = [subprocess.Popen([*node, str(FPS), str(k), str(a.workers)]) for k in range(a.workers)]
    if any([p.wait() for p in ps]):
        sys.exit("a frame worker failed")

    mix = np.zeros(int((t + 0.1) * RATE))
    def add(at, x):
        i = int(at * RATE); mix[i:i + len(x)] += x[:len(mix) - i]
    for at, x in clips:
        add(at, 0.9 * x / (np.max(np.abs(x)) + 1e-9) if np.any(x) else x)
    start = {s["id"]: s["start"] for s in tl}
    for sid, dt, seq in (("note", 1.3, (880, 1175)), ("correct", 0.9, (880, 1175)), ("understood", 0.4, (660, 990)), ("unsafe", 0.1, (880, 1175)), ("recheck", 0.7, (330, 262)), ("recheck", 3.4, (660, 990))):
        for j, f in enumerate(seq):
            add(start[sid] + dt + 0.13 * j, cue(f, 0.5, 0.10))
    wav = a.work / "sound.wav"
    sf.write(wav, 0.95 * mix / max(1.0, np.max(np.abs(mix))), RATE)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", str(a.work / "f%05d.jpg"), "-i", str(wav), "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
                    "-c:v", "libx264", "-crf", "20", "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-ar", str(RATE), "-shortest", "-movflags", "+faststart", str(OUT)], check=True)
    n = len(list(a.work.glob("f*.jpg")))
    for f in a.work.glob("f*.jpg"):
        f.unlink()
    print(f"{OUT} {t:.1f} s, {n} frames, {OUT.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
