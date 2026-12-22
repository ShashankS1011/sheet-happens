@echo off
setlocal
set "SCRIPT_DIR=%~dp0"
where python >nul 2>nul && (
  python "%SCRIPT_DIR%sheet-happens\scripts\sheetfix.py" %*
  exit /b %ERRORLEVEL%
)
python3 "%SCRIPT_DIR%sheet-happens\scripts\sheetfix.py" %*
exit /b %ERRORLEVEL%
