@echo off
rem Builds dist\MotionCricket.exe (needs Python 3.10+ from python.org, with "Add to PATH" ticked)
python -m pip install -r requirements.txt || goto :err
python -m PyInstaller --noconfirm --onefile --noconsole --name MotionCricket ^
  --paths . --paths launcher ^
  --collect-submodules uvicorn --collect-submodules websockets --collect-submodules fastapi ^
  --hidden-import server --hidden-import h11 --hidden-import tkinter ^
  launcher\launcher.py || goto :err
echo.
echo Done: dist\MotionCricket.exe
pause
exit /b 0
:err
echo Build failed.
pause
exit /b 1
