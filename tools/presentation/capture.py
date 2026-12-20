"""Screenshots and a GIF of the replay page docs/agent.html, taken with headless Chrome through the page's deep links
(agent.html#sc=S2&pol=agent&t=266). Needs Chrome or Edge and ffmpeg.

  python tools/presentation/capture.py shot <name> "<hash>" [width height]
  python tools/presentation/capture.py gif  <name> <scenario> <policy> <t0> <t1> [seconds=9] [fps=8]
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "presentation-assets"
PAGE = (ROOT / "docs" / "agent.html").as_uri()
BROWSER = next(p for p in (r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                           shutil.which("chrome") or "", shutil.which("chromium") or "") if p and Path(p).exists())


def shot(path, frag, w=1600, h=900):
    with tempfile.TemporaryDirectory() as prof:
        subprocess.run([BROWSER, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={prof}", f"--window-size={w},{h}",
                        "--virtual-time-budget=3000", f"--screenshot={path}", f"{PAGE}#{frag}"], check=True, capture_output=True, timeout=120)


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "shot":
        p = OUT / "screenshots" / f"{a[1]}.png"
        shot(p, a[2], *(int(x) for x in a[3:5]))
        print("wrote", p.name)
    else:
        name, sc, pol, t0, t1 = a[1], a[2], a[3], float(a[4]), float(a[5])
        secs, fps = float(a[6]) if len(a) > 6 else 9.0, int(a[7]) if len(a) > 7 else 8
        n = int(secs * fps)
        with tempfile.TemporaryDirectory() as tmp:
            for i in range(n):
                shot(Path(tmp) / f"f_{i:04d}.png", f"sc={sc}&pol={pol}&t={t0 + (t1 - t0) * i / (n - 1):.2f}", 1280, 720)
            out = OUT / "gif" / f"{name}.gif"
            vf = f"fps={fps},scale=960:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=128[p];[b][p]paletteuse=dither=bayer:bayer_scale=4"
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(fps), "-i", str(Path(tmp) / "f_%04d.png"), "-vf", vf, str(out)], check=True)
        print("wrote", out.name, out.stat().st_size // 1024, "kB", f"{n} frames, {secs:.0f} s, sim time {t0:.0f}-{t1:.0f} s")
