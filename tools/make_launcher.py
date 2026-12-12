"""Make the double-click launchers of the host console in the repository root.

    python tools/make_launcher.py

Writes
  wafer_gem/console/whr.ico   the app icon (the console's logo, 16 to 256 px)
  WHR Control.bat             double-click: starts `python -m wafer_gem demo --operator-view` without a console window
  WHR Control.lnk             Windows shortcut with the icon (absolute paths, so it is made per machine, not committed)

The .bat finds pythonw.exe next to python.exe, so no terminal stays open; errors go to wafer_gem/runs/console.log.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ICO = ROOT / "wafer_gem" / "console" / "whr.ico"
BAT = ROOT / "WHR Control.bat"
LNK = ROOT / "WHR Control.lnk"

BAT_TEXT = r"""@echo off
rem WHR Control: SECS/GEM host console with the virtual wafer handling robot (python -m wafer_gem demo --operator-view, the console as for a real tool).
rem Made by tools/make_launcher.py. Log: wafer_gem\runs\console.log
cd /d "%~dp0"
where pythonw >nul 2>nul && (start "" pythonw -m wafer_gem demo --operator-view & exit /b)
rem no pythonw on PATH: run with python and keep the window open on an error
python -m wafer_gem demo --operator-view || pause
"""


def make_icon():
    from PySide6.QtGui import QGuiApplication, QImage, QPainter
    from PySide6.QtCore import Qt

    app = QGuiApplication.instance() or QGuiApplication([])  # noqa: F841 - needed for QPixmap
    sys.path.insert(0, str(ROOT))
    from wafer_gem.console.app import logo_pixmap

    img = QImage(256, 256, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.drawPixmap(0, 0, logo_pixmap(128).scaled(256, 256, Qt.KeepAspectRatio, Qt.SmoothTransformation))
    p.end()
    png = ICO.with_suffix(".png")
    img.save(str(png))
    from PIL import Image
    Image.open(png).save(ICO, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    png.unlink()


def make_shortcut():
    pyw = Path(sys.executable).with_name("pythonw.exe")
    target = pyw if pyw.exists() else Path(sys.executable)
    ps = (f"$s = (New-Object -ComObject WScript.Shell).CreateShortcut('{LNK}');"
          f"$s.TargetPath = '{target}'; $s.Arguments = '-m wafer_gem demo --operator-view';"
          f"$s.WorkingDirectory = '{ROOT}'; $s.IconLocation = '{ICO},0';"
          f"$s.Description = 'WHR Control: SECS/GEM host console'; $s.Save()")
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True)


def main():
    make_icon()
    BAT.write_bytes(BAT_TEXT.replace("\n", "\r\n").encode("ascii"))
    if sys.platform == "win32" and shutil.which("powershell"):
        make_shortcut()
    for f in (ICO, BAT, LNK):
        print(f"{'wrote' if f.exists() else 'missing'} {f.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
