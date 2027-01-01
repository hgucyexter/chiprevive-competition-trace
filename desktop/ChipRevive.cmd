@echo off
setlocal
rem ChipRevive GUI 启动脚本（开源版：自动探测 Python，可用 CHIPREVIVE_PYTHON 显式指定）
if defined CHIPREVIVE_PYTHON if exist "%CHIPREVIVE_PYTHON%" (
    start "" "%CHIPREVIVE_PYTHON%" "%~dp0app\gui.py"
    endlocal & exit /b 0
)
set "PYW="
for %%V in (Python312 Python311 Python313 Python310) do (
    if not defined PYW if exist "%LOCALAPPDATA%\Programs\Python\%%V\pythonw.exe" set "PYW=%LOCALAPPDATA%\Programs\Python\%%V\pythonw.exe"
)
if not defined PYW (for %%V in (Python312 Python311 Python313 Python310) do (
    if not defined PYW if exist "%LOCALAPPDATA%\Programs\Python\%%V\python.exe" set "PYW=%LOCALAPPDATA%\Programs\Python\%%V\python.exe"
))
if not defined PYW set "PYW=pythonw.exe"
start "" "%PYW%" "%~dp0app\gui.py"
endlocal
