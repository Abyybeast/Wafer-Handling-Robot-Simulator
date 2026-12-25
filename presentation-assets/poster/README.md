# Competition poster

Two A-ratio posters (2100 x 2970 px, prints A2 to A0) for YAI Singapore 2026/27, AI Robotics & Smart Devices track.
`poster_v2.html` is the version in use; `poster.html` (version 1) is kept as it was, with the
numbers of agent version 2.

- Pictures of version 2: `assets/p_*`, made by `python tools/presentation/poster_figures.py` (plots and render crops) and
  `node tools/presentation/capture_poster.js` (replay and 3D page), plus the QR code. No outside photos.
- Numbers: agent version 7, the demo version since 2026-12-24, from `results/v4/compare7.md`, `results/v4/beam_layout.md`,
  `results/stress/hard.md`, `results/gem_link/link.md` and the run files in `results/v4/*_v7_r1/`. Version 6 appears only as the
  comparison (fault plot, section 8). The fault plot shows 98 of 100 as counted and 100 for the simulator as it is now, with the
  note that the second number is not a blind result. The small drawings of the six kinds of note are SVG in the HTML. The
  unsafe note in section 4 is T38, in Mandarin, with the translation from `wafer_agent/notes7_english.json`.
- Fonts: Oswald, Inter and JetBrains Mono (Google Fonts).
- Build: `node render_poster.mjs <abs path to poster_v2.html> <out.png> <out.pdf>` (competition-poster-builder
  skill). Exports go to `export/` (git-ignored). Send the PNG: some PDF viewers draw
  the shadows and see-through layers of the PDF as dark spots.
- Checked on 2026-12-26 (`export/..._Poster_v11.png`, 4200 x 5940 px): the render script reports no issue (nothing past the sheet, smallest
  text 14 px). The QR code is 200 px wide since then (150 before). A decoder (jsQR) reads it from pictures of the whole poster that are 1000 to
  4200 px wide, with blur, a tilt of 2 to 5 degrees, noise and less light added; at 800 px, and in a very dark and blurred picture, it does not.
- Paper size: the smallest text is 5.6 pt on A3, 7.9 pt on A2 and 11.2 pt on A1, so print it on A2 or larger. The PNG has 254 dpi on A2 and 180 dpi on A1.
  In grey the bars and numbers stay readable. Not checked: a scan with a real phone, and the colours on paper.
