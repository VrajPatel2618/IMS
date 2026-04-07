@echo off
title Padmani Stores — AI Stock Manager
color 0A
cls
echo.
echo  ============================================
echo   Padmani Stores - AI Stock Management
echo  ============================================
echo.
echo  Starting Django server...
echo.
echo  On this computer open:
echo  http://127.0.0.1:8000/
echo.
echo  On your PHONE (same WiFi) open:
echo  http://10.73.19.252:8000/
echo.
cd /d "%~dp0"
start "" http://127.0.0.1:8000/
python manage.py runserver 0.0.0.0:8000
pause
