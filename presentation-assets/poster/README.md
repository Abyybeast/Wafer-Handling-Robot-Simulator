# Competition poster

Two A-ratio posters (2100 x 2970 px, prints A2 to A0) for YAI Singapore 2026/27, AI Robotics & Smart Devices track.
`poster_v2.html` is the version in use; `poster.html` (version 1) is kept.

- Pictures of version 2: `assets/p_*`, made by `python tools/presentation/poster_figures.py` (plots and render crops) and
  `node tools/presentation/capture_poster.js` (replay and 3D page), plus the QR code. The fault drawings are SVG in the
  HTML. No outside photos.
- Numbers: copied from the deck, which takes them from `results/`.
- Fonts: Oswald, Inter and JetBrains Mono (Google Fonts).
- Build: `node render_poster.mjs <abs path to poster_v2.html> <out.png> <out.pdf>` (competition-poster-builder
  skill). Exports go to `export/` (git-ignored). Send the PNG: some PDF viewers draw
  the shadows and see-through layers of the PDF as dark spots.
