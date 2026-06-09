@echo off
cd /d c:\QuestionBankTest
title [5550] Realtime Server
color 0C
echo.
echo =========================================
echo    REALTIME SERVER
echo    Running on: http://localhost:5550
echo =========================================
echo.
call .venv\Scripts\activate.bat
python appRealtime.py
pause
