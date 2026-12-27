@echo off
setlocal
pushd "%~dp0" || exit /b 1
for %%V in (3.12 3.13 3.11) do (
    py -%%V -c "import sys" >nul 2>&1
    if not errorlevel 1 (
        py -%%V start_dashboard.py
        goto finished
    )
)
python -c "import sys;sys.exit(sys.version_info < (3,11))" >nul 2>&1
if errorlevel 1 (
    echo Install Python 3.12 for Streamlit. Opening the offline results instead.
    start "" "Open_DNS_Analyzer.html"
    pause
    popd
    exit /b 1
)
python start_dashboard.py
:finished
set "rc=%errorlevel%"
if not "%rc%"=="0" pause
popd
exit /b %rc%
