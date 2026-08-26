@echo off
setlocal EnableDelayedExpansion
echo ========================================
echo    AI Girlfriend - Installer
echo ========================================
echo.

set "TARGET_PYTHON="

:: 1. Try to find conda
where conda >nul 2>&1
if %errorlevel% equ 0 (
    echo [1/4] Found conda, checking conda environments...

    :: Try known conda env paths
    set "CONDA_BASE=D:\ProgramData\Anaconda"
    for %%e in (llm galgame AI_fund base pynum QFT thesis ai4sci) do (
        if "!TARGET_PYTHON!"=="" (
            if exist "!CONDA_BASE!\envs\%%e\python.exe" (
                "!CONDA_BASE!\envs\%%e\python.exe" -c "import openai; import tkinter" >nul 2>&1
                if !errorlevel! equ 0 (
                    set "TARGET_PYTHON=!CONDA_BASE!\envs\%%e\python.exe"
                    echo   Using conda env: %%e
                )
            )
        )
    )

    :: If no suitable env, try to create one
    if "!TARGET_PYTHON!"=="" (
        echo   No suitable env found, creating 'llm' environment...
        call conda create -n llm python=3.13 -y >nul 2>&1
        if exist "!CONDA_BASE!\envs\llm\python.exe" (
            set "TARGET_PYTHON=!CONDA_BASE!\envs\llm\python.exe"
            echo   Created and using: llm
        )
    )
)

:: 2. If no conda or no suitable env, try system Python
if "!TARGET_PYTHON!"=="" (
    echo [1/4] No conda or suitable conda env, checking system Python...
    for %%v in (314 313 312 311) do (
        if "!TARGET_PYTHON!"=="" (
            set "SYS_PY=C:\Users\%USERNAME%\AppData\Local\Programs\Python\Python%%v\python.exe"
            if exist "!SYS_PY!" (
                "!SYS_PY!" --version >nul 2>&1
                if !errorlevel! equ 0 (
                    set "TARGET_PYTHON=!SYS_PY!"
                )
            )
        )
    )
    :: Try python from PATH as last resort
    if "!TARGET_PYTHON!"=="" (
        for /f "tokens=*" %%p in ('where python 2^>nul') do (
            if "!TARGET_PYTHON!"=="" (
                "%%p" --version >nul 2>&1
                if !errorlevel! equ 0 (
                    set "TARGET_PYTHON=%%p"
                )
            )
        )
    )
    if not "!TARGET_PYTHON!"=="" (
        echo   Using system Python: !TARGET_PYTHON!
    )
)

:: 3. If still no Python, fail
if "!TARGET_PYTHON!"=="" (
    echo.
    echo [ERROR] No Python found!
    echo.
    echo Please install Python 3.11+ from: https://www.python.org/downloads/
    echo Or install conda (Anaconda/Miniconda).
    echo.
    pause
    exit /b 1
)

echo   Python: !TARGET_PYTHON!
"!TARGET_PYTHON!" --version

:: 4. Create venv
echo.
echo [2/4] Setting up virtual environment...
if exist "venv\Scripts\python.exe" (
    echo   venv already exists, reusing
) else (
    "!TARGET_PYTHON!" -m venv venv
    if !errorlevel! neq 0 (
        echo [ERROR] Failed to create virtual environment
        pause
        exit /b 1
    )
    echo   venv created
)
set "RUN_PYTHON=venv\Scripts\python.exe"

:: 5. Install dependencies
echo [3/4] Checking dependencies...
"%RUN_PYTHON%" -c "import openai; import PIL; import PyQt5" >nul 2>&1
if %errorlevel% neq 0 (
    echo   Installing dependencies...
    "%RUN_PYTHON%" -m pip install openai Pillow PyQt5
    if !errorlevel! neq 0 (
        echo [ERROR] Failed to install dependencies
        pause
        exit /b 1
    )
) else (
    echo   Dependencies already installed
)

:: 6. Check config file
echo [4/4] Checking config file...
if not exist "config.txt" (
    echo [WARN] config.txt not found, creating example config...
    echo api_key=YOUR_API_KEY > config.txt
    echo api_base=https://dashscope.aliyuncs.com/compatible-mode/v1 >> config.txt
    echo model=qwen3.6-flash >> config.txt
    echo vision_model=qwen-vl-plus >> config.txt
    echo image_gen_model=wanx2.1-t2i-turbo >> config.txt
    echo.
    echo Please edit config.txt with your API Key before running!
) else (
    echo   config.txt exists
)

:: 7. Update run.bat
echo @echo off > run.bat
echo if not exist "config.txt" ( >> run.bat
echo     echo [ERROR] config.txt not found >> run.bat
echo     pause >> run.bat
echo     exit /b 1 >> run.bat
echo ) >> run.bat
echo "%RUN_PYTHON%" main.py >> run.bat

echo.
echo ========================================
echo    Installation complete!
echo ========================================
echo.
echo Double-click "run.bat" to start the app.
echo.
pause
