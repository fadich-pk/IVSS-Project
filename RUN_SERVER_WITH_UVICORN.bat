@echo off
echo Starting IVSS Server with Uvicorn (ASGI)...
echo.

REM Check if uvicorn is installed
pip show uvicorn >nul 2>&1
if %errorlevel% neq 0 (
    echo Installing uvicorn...
    pip install uvicorn
    if %errorlevel% neq 0 (
        echo Failed to install uvicorn. Please install it manually with: pip install uvicorn
        pause
        exit /b 1
    )
)

echo Starting server with uvicorn...
echo Access the application at: http://127.0.0.1:8000
echo.
uvicorn ivss_backend.asgi:application --host 127.0.0.1 --port 8000 --reload