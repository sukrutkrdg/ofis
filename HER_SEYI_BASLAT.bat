@echo off
cd /d "%~dp0"
if exist "data\BEKCI_DUR" del /q "data\BEKCI_DUR"
start "" "%~dp0.venv\Scripts\pythonw.exe" "%~dp0bekci.pyw"
echo Her sey baslatildi. Bu pencere kapanabilir.
timeout /t 4 >nul
