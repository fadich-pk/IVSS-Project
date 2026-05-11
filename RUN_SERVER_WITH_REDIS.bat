@echo off
echo Starting IVSS Server with Redis Support...

REM Check if Redis is installed and running
echo Checking Redis server status...
d:\IVSS-Project\redis\Redis-x64-5.0.14.1\redis-cli.exe -p 6380 ping >nul 2>&1
if %errorlevel% neq 0 (
    echo Redis server is not running. Please start Redis server first.
    echo You can start Redis using: d:\IVSS-Project\redis\Redis-x64-5.0.14.1\redis-server.exe ..\redis.conf
    echo.
    echo If Redis is not installed, please install it from https://redis.io/download
    echo For Windows, you can use WSL or install Redis from Microsoft's repository
    echo.
    pause
    exit /b 1
) else (
    echo Redis server is running.
)

echo.
echo Starting IVSS application with ASGI server...
echo.

REM Start the Django application with Daphne
daphne -b 127.0.0.1 -p 8000 ivss_backend.asgi:application

pause