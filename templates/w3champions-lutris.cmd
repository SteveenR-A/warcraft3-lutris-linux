@echo off
net.exe query "Bonjour Service" >nul 2>&1
if %errorlevel%==0 (
  net.exe stop "Bonjour Service" >nul 2>&1
  net.exe start "Bonjour Service" >nul 2>&1
)
tasklist /FI "IMAGENAME eq Battle.net.exe" | find /I "Battle.net.exe" >nul
if errorlevel 1 (
  start "" "C:\Program Files (x86)\Battle.net\Battle.net.exe"
  ping -n 11 127.0.0.1 >nul
)
"C:\Program Files\W3Champions\W3Champions.exe"
