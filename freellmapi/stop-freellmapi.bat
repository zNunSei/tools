@echo off
echo Stopping FreeLLMAPI server...
python C:\Projetos\agent-toolkit\freellmapi-router\scripts\call_freellmapi.py --stop
if %ERRORLEVEL% NEQ 0 (
    for /f "tokens=5" %%a in ('netstat -ano -p tcp ^| findstr :3001 ^| findstr LISTENING') do (
        taskkill /F /T /PID %%a >nul 2>&1
    )
)
echo Done.
