@echo off
echo Setting up IVSS with Redis...

REM Start Redis server in background
echo Starting Redis server...
start /min "" "d:\IVSS-Project\redis\Redis-x64-5.0.14.1\redis-server.exe"

REM Wait a few seconds for Redis to start
timeout /t 5 /nobreak >nul

REM Start the IVSS server
echo Starting IVSS server with Redis support...
cd /d "d:\IVSS-Project"
RUN_SERVER_WITH_REDIS.bat