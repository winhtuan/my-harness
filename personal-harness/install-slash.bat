@echo off
chcp 65001 >nul
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0shell\install-slash.ps1"
if errorlevel 1 (
  echo Cài /harness thất bại.
  if /I not "%~1"=="nopause" pause
  exit /b 1
)
echo.
echo Cursor và Claude: gõ /harness
echo Antigravity: gõ /harness
echo ChatGPT: gõ @harness
echo Codex: gõ $harness hoặc mở /skills
echo Mở lại app sau khi cài.
if /I not "%~1"=="nopause" pause
