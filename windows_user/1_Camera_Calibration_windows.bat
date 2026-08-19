@echo off
setlocal EnableExtensions
set "PROJECT_ROOT=%~dp0.."
set "ENV_NAME=typing_capture"
set "POPUP_FLAG=%PROJECT_ROOT%\.typing_capture_first_launch_notice"

echo Initializing Tung Wah Typing Capture...
echo The first launch may take 5-15 minutes depending on internet speed.
echo Please do not close this window.
echo.

if not exist "%POPUP_FLAG%" (
  powershell -NoProfile -Command "Add-Type -AssemblyName PresentationFramework; [System.Windows.MessageBox]::Show('Initializing Tung Wah Typing Capture.`nThe first launch may take 5-15 minutes depending on internet speed.`nPlease do not close the terminal window.','Tung Wah Typing Capture')" >nul 2>nul
  type nul > "%POPUP_FLAG%" 2>nul
)

cd /d "%PROJECT_ROOT%" || goto error

echo [1/4] Checking Conda...
set "CONDA_CMD="
set "CONDA_ACTIVATE="
where conda >nul 2>nul
if not errorlevel 1 (
  for /f "delims=" %%i in ('where conda') do if not defined CONDA_CMD set "CONDA_CMD=%%i"
)
if not defined CONDA_CMD if exist "%USERPROFILE%\anaconda3\Scripts\conda.exe" set "CONDA_CMD=%USERPROFILE%\anaconda3\Scripts\conda.exe"
if not defined CONDA_CMD if exist "%USERPROFILE%\anaconda3\condabin\conda.bat" set "CONDA_CMD=%USERPROFILE%\anaconda3\condabin\conda.bat"
if not defined CONDA_CMD if exist "%USERPROFILE%\miniconda3\Scripts\conda.exe" set "CONDA_CMD=%USERPROFILE%\miniconda3\Scripts\conda.exe"
if not defined CONDA_CMD if exist "%USERPROFILE%\miniconda3\condabin\conda.bat" set "CONDA_CMD=%USERPROFILE%\miniconda3\condabin\conda.bat"
if not defined CONDA_CMD if exist "%USERPROFILE%\miniforge3\Scripts\conda.exe" set "CONDA_CMD=%USERPROFILE%\miniforge3\Scripts\conda.exe"
if not defined CONDA_CMD if exist "%USERPROFILE%\miniforge3\condabin\conda.bat" set "CONDA_CMD=%USERPROFILE%\miniforge3\condabin\conda.bat"
if not defined CONDA_CMD if exist "%USERPROFILE%\AppData\Local\anaconda3\Scripts\conda.exe" set "CONDA_CMD=%USERPROFILE%\AppData\Local\anaconda3\Scripts\conda.exe"
if not defined CONDA_CMD if exist "%USERPROFILE%\AppData\Local\anaconda3\condabin\conda.bat" set "CONDA_CMD=%USERPROFILE%\AppData\Local\anaconda3\condabin\conda.bat"
if not defined CONDA_CMD if exist "%ProgramData%\anaconda3\Scripts\conda.exe" set "CONDA_CMD=%ProgramData%\anaconda3\Scripts\conda.exe"
if not defined CONDA_CMD if exist "%ProgramData%\anaconda3\condabin\conda.bat" set "CONDA_CMD=%ProgramData%\anaconda3\condabin\conda.bat"
if defined CONDA_CMD (
  for /f "delims=" %%i in ('call "%CONDA_CMD%" info --base') do set "CONDA_BASE=%%i"
  if exist "%CONDA_BASE%\Scripts\activate.bat" set "CONDA_ACTIVATE=%CONDA_BASE%\Scripts\activate.bat"
)
if not defined CONDA_ACTIVATE (
  echo Conda was not found. Please install Miniconda and run this file again.
  goto error
)

echo Using existing Conda: %CONDA_CMD%
echo Using Conda activate script: %CONDA_ACTIVATE%
echo Using environment: %ENV_NAME%

call "%CONDA_ACTIVATE%" || goto error

echo [2/4] Checking environment...
conda env list | findstr /R /C:"^%ENV_NAME% " >nul 2>nul
if errorlevel 1 (
  echo Creating environment '%ENV_NAME%' with Python 3.11...
  conda create -y -n "%ENV_NAME%" python=3.11 || goto error
  set "NEED_INSTALL=1"
) else (
  echo Environment '%ENV_NAME%' already exists.
  set "NEED_INSTALL=0"
)

call conda activate "%ENV_NAME%" || goto error

echo [3/4] Preparing Python packages...
echo If this is the first launch, the software may download large packages such as MediaPipe and OpenCV. This is normal.
if "%NEED_INSTALL%"=="1" (
  python -m pip install --upgrade pip || goto error
  python -m pip install -r "%PROJECT_ROOT%\requirements.txt" || goto error
) else (
  echo Packages are assumed ready. Skipping reinstall.
)

echo [4/4] Running camera preflight check...
cd /d "%PROJECT_ROOT%\calibration" || goto error
python preflight_camera_check.py
if errorlevel 1 (
  echo.
  echo Camera preflight check failed or was cancelled. Please fix the issue before running calibration again.
  goto error
)

echo [4/4] Starting camera calibration...
python calib.py calibration_settings.yaml
if errorlevel 1 goto error
call conda deactivate >nul 2>nul
exit /b 0

:error
echo.
echo An error occurred. Please take a screenshot and send it to the project maintainer.
call conda deactivate >nul 2>nul
pause
exit /b 1
