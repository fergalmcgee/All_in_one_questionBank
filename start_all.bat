@echo off
REM Start all three servers in separate windows
cd /d c:\QuestionBankTest

echo Starting all three servers...
echo.
echo - Question Bank (9875)
echo - Student Practice (9100)
echo - Realtime (5550)
echo.

start "Question Bank [9875]" cmd /k call start_qb.bat
timeout /t 2
start "Student Practice [9100]" cmd /k call start_sp.bat
timeout /t 2
start "Realtime [5550]" cmd /k call start_rt.bat

echo.
echo All servers started! Check the new windows.
pause
