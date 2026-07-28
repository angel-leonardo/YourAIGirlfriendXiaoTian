@echo off
set "CONDA_PYTHON=D:\ProgramData\Anaconda\envs\galgame\python.exe"

if not exist "%CONDA_PYTHON%" (
    echo [ERROR] Python environment not found
    echo Please run install.bat first
    pause
    exit /b 1
)

if not exist "config.txt" (
    echo [ERROR] config.txt not found
    echo Please create config.txt with your API config first
    pause
    exit /b 1
)

%CONDA_PYTHON% girlfriend.py
