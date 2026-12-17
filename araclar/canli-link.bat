@echo off
rem Calisan siteye internetten acilan gecici bir link verir. Once siteyi baslat.
where cloudflared >nul 2>nul
if errorlevel 1 goto kur
cloudflared tunnel --url http://localhost:8000
pause
exit /b
:kur
echo cloudflared kurulu degil. Kurmak icin: winget install Cloudflare.cloudflared
pause
