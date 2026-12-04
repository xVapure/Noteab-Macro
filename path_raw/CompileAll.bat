@echo off

if not "%1"=="conhost" (
    start "" conhost "%~f0" conhost
    exit /b
)
mode con: cols=130 lines=30

setlocal

set "VENV=%~dp0..\_python_"
set "SCRIPT=%~dp0CompilePath.py"

if exist "%VENV%\Scripts\activate.bat" (
    call "%VENV%\Scripts\activate.bat"
) else (
    python -m venv _python_
    call "%VENV%\Scripts\activate.bat"
)

"%VENV%\Scripts\python.exe" "%SCRIPT%"
call deactivate
pause
exit