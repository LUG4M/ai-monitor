@echo off
rem Compila AIMonitor.exe en la carpeta dist\
pip install -r requirements-dev.txt
pyinstaller --onefile --noconsole --name AIMonitor --paths src run.py
echo.
echo Listo: dist\AIMonitor.exe
pause
