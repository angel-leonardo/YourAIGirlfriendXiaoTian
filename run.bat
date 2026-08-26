@echo off
if not exist "config.txt" (
    echo [ERROR] config.txt not found
    pause
    exit /b 1
)
D:\ProgramData\Anaconda\envs\llm\python.exe main.py
