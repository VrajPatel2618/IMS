@echo off
title Padmani Stores - Stock Management
color 0A
cls
echo.
echo  ============================================
echo   Padmani Stores - Stock Management System
echo   Rang Sagar (Paints) + Unnati (Hardware)
echo  ============================================
echo.
echo  Open in browser: http://127.0.0.1:8000/
echo  On same-WiFi device: http://10.73.19.252:8000/
echo.
echo  Login via Google Sign-In only.
echo  Admin: vrajp2800@gmail.com
echo  Rang Sagar: vrajp1600@gmail.com
echo  Unnati: vrajp2500@gmail.com
echo.
cd /d "%~dp0"
start "" http://127.0.0.1:8000/
.venv\Scripts\python manage.py runserver 0.0.0.0:8000
pause
