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
- Checked on 2026-12-24 (`export/..._Poster_v10.png`, 4200 x 5940 px): the render script reports no issue (nothing past the
  sheet, smallest text 14 px, 922 body words), and the QR code read back from the PNG gives the address of the replay page.
  Not checked: a scan from a phone, and the colours on paper.
