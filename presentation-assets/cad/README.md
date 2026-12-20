# CAD meshes for the presentation and the showcase

- Source model: this project's FreeCAD model (`cad/build_model.py`, dimensions in `cad/design.py`). It is the
  project's own design, not a vendor tool. It has 3 process chambers and 2 load locks, the same as the simulator.
- Files: one STL per part group, in metres, at assembled positions. The robot arm is in the pose of the renders
  (facing PM2, wafer centre at 75 % of the station radius).
- Built by: `blender -b -P tools/presentation/render_cad.py` (Blender 5.3), which reads `cad/mesh/parts.json`
  and also writes the PNG renders in `../renders/`. `-- --top` renders the top views only, `-- --turntable <dir>`
  the frames of the turntable video.
- OpenSCAD was not used: a second model would not match the dimensions the results come from.
