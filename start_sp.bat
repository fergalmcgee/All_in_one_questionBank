@echo off
cd /d c:\QuestionBankTest
title [9100] Student Practice Server
color 0A
echo.
echo =========================================
echo    STUDENT PRACTICE SERVER
echo    Running on: http://localhost:9100
echo =========================================
echo.
call .venv\Scripts\activate.bat
python appStudent.py
pause
