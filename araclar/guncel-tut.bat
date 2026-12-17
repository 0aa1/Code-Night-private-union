@echo off
rem Dakikada bir GitHub'dan yeni kodu ceker. Pencere acik kaldikca calisir.
cd /d "%~dp0.."
:dongu
echo %time%
git pull --ff-only
timeout /t 60 /nobreak >nul
goto dongu
