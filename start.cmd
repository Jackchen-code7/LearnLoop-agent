@echo off
REM ===========================================================================
REM  MKAP one-click launcher (Windows)
REM
REM  This file only locates a Python 3 interpreter that can run the launcher
REM  itself (standard library only). All real logic lives in:
REM      scripts\launch.py
REM  Keeping one implementation avoids two launchers drifting apart.
REM
REM  Usage:
REM      start.cmd                     backend + frontend
REM      start.cmd -BackendOnly        backend only
REM      start.cmd -Stop               stop everything
REM      start.cmd -DataDir D:\data    separate data directory
REM      start.cmd -NoBrowser
REM      start.cmd -Python <path>      explicit interpreter for the backend
REM      start.cmd -Force              start even if the port is in use
REM ===========================================================================
setlocal
chcp 65001 >nul

set "ROOT=%~dp0"
set "PY="

if exist "%ROOT%.venv\Scripts\python.exe" set "PY=%ROOT%.venv\Scripts\python.exe"
if not defined PY if defined MKAPP_PYTHON if exist "%MKAPP_PYTHON%" set "PY=%MKAPP_PYTHON%"
if not defined PY for %%D in (C D E F) do if not defined PY if exist "%%D:\miniconda\python.exe" set "PY=%%D:\miniconda\python.exe"
if not defined PY for %%P in (python.exe) do set "PY=%%~$PATH:P"
if not defined PY if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" set "PY=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
if not defined PY if exist "%LOCALAPPDATA%\Programs\Python\Python311\python.exe" set "PY=%LOCALAPPDATA%\Programs\Python\Python311\python.exe"

if not defined PY (
  echo [error] Python 3.11+ not found.
  echo         Install Python, or set MKAPP_PYTHON to a python.exe path.
  echo.
  pause
  exit /b 1
)

"%PY%" "%ROOT%scripts\launch.py" %*
set "CODE=%ERRORLEVEL%"
if not "%CODE%"=="0" (
  echo.
  pause
)
exit /b %CODE%
