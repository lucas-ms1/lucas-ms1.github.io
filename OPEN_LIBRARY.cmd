@echo off
cd /d "%~dp0"
python scripts\download_library_covers.py --open
if errorlevel 1 (
  echo.
  echo The cover download did not finish. The existing prototype is still saved.
  pause
)
