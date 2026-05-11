@echo off
echo Starting IVSS Server with WebSocket Support...
echo.

REM Check if daphne is installed
pip show daphne >nul 2>&1
if %errorlevel% neq 0 (
    echo Installing daphne...
    pip install daphne
    if %errorlevel% neq 0 (
        echo Failed to install daphne. Please install it manually with: pip install daphne
        pause
        exit /b 1
    )
)

echo Starting server with daphne...
echo Access the application at: http://127.0.0.1:8000
echo.
daphne -b 127.0.0.1 -p 8000 ivss_backend.asgi:application