# Competition poster

Two A-ratio posters (2100 x 2970 px, prints A2 to A0) for YAI Singapore 2026/27, AI Robotics & Smart Devices track.
`poster_v2.html` is the version in use; `poster.html` (version 1) is kept as it was, with the
numbers of agent version 2.

- Pictures of version 2: `assets/p_*`, made by `python tools/presentation/poster_figures.py` (plots and render crops) and
  `node tools/presentation/capture_poster.js` (replay and 3D page), plus the QR code. No outside photos.
- Numbers: agent version 6 (the demo version), from `results/v4/compare6.md`, `results/stress/beams.md` and the run files in
  `results/v4/`. The figure "4 languages" in the top strip and section 8 are agent version 7 (tested 2026-12-24), from
  `results/v4/compare7.md` and `results/gem_link/link.md`; the line on the light beams in section 9 is from
  `results/v4/beam_layout.md`. The small drawings of the six kinds of note are SVG in the HTML.
- Fonts: Oswald, Inter and JetBrains Mono (Google Fonts).
- Build: `node render_poster.mjs <abs path to poster_v2.html> <out.png> <out.pdf>` (competition-poster-builder
  skill). Exports go to `export/` (git-ignored). Send the PNG: some PDF viewers draw
  the shadows and see-through layers of the PDF as dark spots.
