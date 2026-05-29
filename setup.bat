@echo off
title FaceAttend - Setup & Launcher
color 0A

echo.
echo  =====================================================
echo     FaceAttend - Face Recognition Attendance System
echo     Setup Script (OpenCV LBPH Edition)
echo  =====================================================
echo.

:: Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo  [ERROR] Python is not installed or not in PATH.
    echo  Please install Python 3.9+ from https://python.org
    pause
    exit /b 1
)

echo  [OK] Python found.

:: Upgrade pip
echo.
echo  [1/3] Upgrading pip...
python -m pip install --upgrade pip --quiet

:: Install packages
echo  [2/3] Installing required packages...
echo  (This includes opencv-contrib-python, openpyxl, Pillow, numpy)
python -m pip install -r requirements.txt --quiet

:: Create necessary directories
echo  [3/3] Initializing directories...
if not exist "known_faces" mkdir known_faces
if not exist "attendance_records" mkdir attendance_records
if not exist "models" mkdir models

echo.
echo  =====================================================
echo     Installation complete!
echo  =====================================================
echo.
echo  Starting FaceAttend...
echo.

python main.py

pause
