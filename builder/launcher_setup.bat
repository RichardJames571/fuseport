@echo off
rem RecompLauncher's setup step for fuseport (recomplauncher.json, "prepare"): run by the launcher with no window.
rem The player's files come in FUSEPORT_GAME and FUSEPORT_UPDATE (environment variables, so any path works).
rem Players who don't use RecompLauncher start FuseportBuilder.exe instead and never need this.
powershell -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "%~dp0launcher_setup.ps1"
exit /b %ERRORLEVEL%