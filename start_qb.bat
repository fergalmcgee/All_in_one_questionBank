@echo off
cd /d c:\QuestionBankTest
title [9875] Question Bank Server
color 0B
echo.
echo =========================================
echo    QUESTION BANK SERVER
echo    Running on: http://localhost:9875
echo =========================================
echo.
call .venv\Scripts\activate.bat
python app.py
pause
