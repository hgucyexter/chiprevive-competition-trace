@echo off
setlocal
set "PYW=C:\Users\11628\AppData\Local\Programs\Python\Python312\pythonw.exe"
if not exist "%PYW%" set "PYW=C:\Users\11628\AppData\Local\Programs\Python\Python312\python.exe"
start "" "%PYW%" "%~dp0app\gui.py"
endlocal
