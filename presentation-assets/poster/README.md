# Competition poster

Two A-ratio posters (2100 x 2970 px, prints A2 to A0) for YAI Singapore 2026/27, AI Robotics & Smart Devices track.
`poster_v2.html` is the version in use; `poster.html` (version 1) is kept.

- Pictures: renders, screenshots and plots from `../renders/`, `../showcase/`, `../screenshots/` and `../figures/`,
  plus crops of them and a QR code to the replay page in `assets/`. No outside photos.
- Numbers: copied from the deck, which takes them from `results/`.
- Fonts: Oswald, Inter and JetBrains Mono (Google Fonts).
- Build: `node render_poster.mjs <abs path to poster_v2.html> <out.png> <out.pdf>` (competition-poster-builder
  skill). Exports go to `export/` (git-ignored).
