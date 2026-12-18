@echo off
rem WHR Control: SECS/GEM host console with the virtual wafer handling robot (python -m wafer_gem demo --operator-view, the console as for a real tool).
rem Made by tools/make_launcher.py. Log: wafer_gem\runs\console.log
cd /d "%~dp0"
where pythonw >nul 2>nul && (start "" pythonw -m wafer_gem demo --operator-view & exit /b)
rem no pythonw on PATH: run with python and keep the window open on an error
python -m wafer_gem demo --operator-view || pause
