@echo off
chcp 65001 >nul
REM ============================================================
REM  一键初始化并推送 v1 到 GitHub
REM  仓库: https://github.com/huermosy/RAG-.git  分支: main
REM
REM  在本机直接双击运行即可。push 时会弹出 GitHub 登录/授权。
REM  前提: 已安装 Git；GitHub 上已创建好同名空仓库。
REM ============================================================
setlocal
cd /d "%~dp0"

set "REPO=https://github.com/huermosy/RAG-.git"
set "MSG=v1: Telecom CRM smart-service POC (Java + Python decoupled)"

echo === 0. 检查 git ===
where git >nul 2>nul || (echo [失败] 未检测到 git，请先安装 Git for Windows。& pause & exit /b 1)

echo === 1. 清理可能损坏的旧 .git ===
if exist ".git" (
    rmdir /s /q ".git"
    echo 已删除旧 .git
)

echo === 2. git init ===
git init || (echo [失败] git init 出错。& pause & exit /b 1)

echo === 3. 配置提交身份（仅本仓库） ===
git config user.name  "huermosy"
git config user.email "hudaxia2026@outlook.com"

echo === 4. 添加文件（遵循 .gitignore，自动排除 volumes/target/.venv/.env） ===
git add .

echo === 5. 当前将提交的内容（请快速浏览，确认无 deploy/volumes、.env） ===
git status --short

echo === 6. 提交 v1 ===
git commit -m "%MSG%" || (echo [失败] commit 出错（可能没有可提交内容或身份未配置）。& pause & exit /b 1)

echo === 7. 切到 main 分支 ===
git branch -M main

echo === 8. 绑定远程 origin ===
git remote remove origin >nul 2>nul
git remote add origin "%REPO%"
git remote -v

echo === 9. 推送（会弹出 GitHub 登录/授权窗口） ===
git push -u origin main
if errorlevel 1 (
    echo.
    echo [注意] 推送未成功。常见原因：
    echo   - GitHub 上还没创建名为 RAG- 的仓库（先去网页创建一个空仓库）
    echo   - 登录/授权被取消或令牌无效
    echo   - 远程已有内容需要先 pull：git pull --rebase origin main 后再 push
    echo.
)

echo.
echo === 完成 ===
echo 按任意键关闭窗口...
pause >nul
endlocal
