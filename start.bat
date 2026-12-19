@echo off
REM Installs the Python dependencies and opens the CareFlow dashboard.
cd /d "%~dp0"
python -m pip install -r requirements.txt || goto :error
python -m streamlit run app.py
goto :eof
:error
echo Could not install the dependencies. Check that Python 3.9 or later is installed.
pause
