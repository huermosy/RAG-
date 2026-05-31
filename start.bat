@echo off
REM ============================================================
REM  电信 CRM 智能客服 POC —— 双击一键启动
REM  实际逻辑在 start.ps1，这里只是绕过 PowerShell 执行策略调用它。
REM
REM  用法：
REM    直接双击           = 真实 DeepSeek 模式（需已设 DEEPSEEK_API_KEY）
REM    start.bat mock     = Mock 模式，无需 API Key
REM    start.bat skip     = 跳过向量索引重建（快速重启）
REM ============================================================
setlocal
cd /d "%~dp0"

set "ARGS="
:parse
if "%~1"=="" goto run
if /i "%~1"=="mock" set "ARGS=%ARGS% -Mock"
if /i "%~1"=="skip" set "ARGS=%ARGS% -SkipIndex"
shift
goto parse

:run
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start.ps1" %ARGS%
echo.
echo 按任意键关闭本窗口（已启动的服务窗口不受影响）...
pause >nul
endlocal
