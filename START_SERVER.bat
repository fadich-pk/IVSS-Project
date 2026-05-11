@echo off
echo ================================================
echo    IVSS - Intelligent Video Surveillance System
echo ================================================
echo.
echo Starting Django development server with Daphne (WebSocket support)...
echo.
echo Once started, access the application at:
echo.
echo   Main Application: http://localhost:8000/
echo   Admin Panel:      http://localhost:8000/admin/
echo   API Root:         http://localhost:8000/api/
echo.
echo ================================================
echo.

daphne -b 127.0.0.1 -p 8000 ivss_backend.asgi:application

pause
