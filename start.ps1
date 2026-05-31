<#
.SYNOPSIS
    电信 CRM 智能客服 POC —— 一键启动脚本（Windows / PowerShell）

.DESCRIPTION
    按顺序启动三层服务：
      1) Milvus（docker compose，含 etcd + minio）
      2) Python AI 服务（FastAPI / uvicorn，端口 9090）
      3) Java 网关（Spring Boot，端口 8080，AI_BASE_URL 指向 9090）
    并自动构建 FAQ 向量索引、打开浏览器。

    ★ 已修复端口冲突：docker-compose 把 MinIO 映射到主机 9000，
      因此本脚本把 Python 服务固定跑在 9090，并让 Java 网关指向 9090。

.PARAMETER Mock
    使用 LLM_MODE=mock 启动，不调用真实 DeepSeek，无需 API Key（仍需 Milvus）。

.PARAMETER SkipIndex
    跳过向量索引构建（已经建过索引、想快速重启时使用）。

.EXAMPLE
    .\start.ps1
.EXAMPLE
    .\start.ps1 -Mock          # 无 DeepSeek Key 演示
.EXAMPLE
    .\start.ps1 -SkipIndex     # 不重建索引，快速重启
#>
[CmdletBinding()]
param(
    [switch]$Mock,
    [switch]$SkipIndex
)

$ErrorActionPreference = "Stop"
$ROOT       = $PSScriptRoot
$DEPLOY     = Join-Path $ROOT "deploy"
$PY_DIR     = Join-Path $ROOT "python-ai"
$JAVA_DIR   = Join-Path $ROOT "java-gateway"
$VENV       = Join-Path $PY_DIR ".venv"
$PY_PORT    = 9090
$JAVA_PORT  = 8080
$AI_BASE    = "http://localhost:$PY_PORT"

function Info($m)  { Write-Host "[启动] $m" -ForegroundColor Cyan }
function Ok($m)    { Write-Host "[ OK ] $m" -ForegroundColor Green }
function Warn($m)  { Write-Host "[注意] $m" -ForegroundColor Yellow }
function Die($m)   { Write-Host "[失败] $m" -ForegroundColor Red; exit 1 }

function Need($cmd, $hint) {
    if (-not (Get-Command $cmd -ErrorAction SilentlyContinue)) {
        Die "找不到命令 '$cmd'。$hint"
    }
}

# ---------------------------------------------------------------
# 0. 环境检查
# ---------------------------------------------------------------
Info "检查运行环境 ..."
Need "docker" "请先安装并启动 Docker Desktop。"
Need "python" "请安装 Python 3.10+ 并加入 PATH。"
Need "java"   "请安装 JDK 17+。"
Need "mvn"    "请安装 Maven 3.8+ 并加入 PATH（本项目没有 mvnw 包装器）。"

# Java 版本必须 >= 17
$javaVer = (& java -version 2>&1 | Select-String -Pattern '"(\d+)' | Select-Object -First 1).Matches.Groups[1].Value
if ([int]$javaVer -lt 17) {
    Die "检测到 Java 版本为 $javaVer，但 Spring Boot 3 需要 JDK 17+。请切换 JAVA_HOME 到 17 及以上。"
}
Ok "环境检查通过（Java $javaVer）"

# DeepSeek Key 检查（real 模式才需要）
if (-not $Mock) {
    if ([string]::IsNullOrWhiteSpace($env:DEEPSEEK_API_KEY)) {
        Warn "未检测到环境变量 DEEPSEEK_API_KEY。"
        Warn "如果只是想演示，可改用：  .\start.ps1 -Mock"
        Die  "real 模式必须设置 DEEPSEEK_API_KEY，请先设置后重试。"
    }
    $env:LLM_MODE = "real"
    Ok "使用真实 DeepSeek（LLM_MODE=real）"
} else {
    $env:LLM_MODE = "mock"
    Ok "使用 Mock 模式（LLM_MODE=mock，不调用 DeepSeek）"
}

# 统一端口相关环境变量
$env:MILVUS_HOST = "localhost"
$env:MILVUS_PORT = "19530"
$env:AI_BASE_URL = $AI_BASE   # 供 Java 网关读取，避开 MinIO 占用的 9000

# ---------------------------------------------------------------
# 1. 启动 Milvus
# ---------------------------------------------------------------
Info "启动 Milvus（docker compose up -d）..."
Push-Location $DEPLOY
try {
    docker compose up -d | Out-Host
} finally {
    Pop-Location
}

Info "等待 Milvus 就绪（端口 19530）..."
$ready = $false
foreach ($i in 1..60) {
    try {
        $c = New-Object System.Net.Sockets.TcpClient
        $c.Connect("127.0.0.1", 19530)
        $c.Close()
        $ready = $true
        break
    } catch {
        Start-Sleep -Seconds 2
    }
}
if (-not $ready) { Die "等待 60s 后 Milvus 仍未在 19530 端口就绪，请检查 'docker compose ps'。" }
Ok "Milvus 已就绪"

# ---------------------------------------------------------------
# 2. Python 虚拟环境 + 依赖
# ---------------------------------------------------------------
if (-not (Test-Path $VENV)) {
    Info "创建 Python 虚拟环境 .venv ..."
    & python -m venv $VENV
}
$venvPy  = Join-Path $VENV "Scripts\python.exe"
$venvPip = Join-Path $VENV "Scripts\pip.exe"

Info "安装 Python 依赖（首次较慢）..."
& $venvPip install -q --upgrade pip
& $venvPip install -q -r (Join-Path $PY_DIR "requirements.txt")
Ok "Python 依赖就绪"

# ---------------------------------------------------------------
# 3. 构建 FAQ 向量索引（首次会下载 BGE 模型）
# ---------------------------------------------------------------
if (-not $SkipIndex) {
    Info "构建 FAQ 向量索引（首次会下载 BGE 中文模型，请耐心等待）..."
    Push-Location $PY_DIR
    try {
        & $venvPy "scripts\build_index.py"
    } finally {
        Pop-Location
    }
    Ok "向量索引构建完成"
} else {
    Warn "已跳过向量索引构建（-SkipIndex）"
}

# ---------------------------------------------------------------
# 4. 启动 Python AI 服务（新窗口，端口 9090）
# ---------------------------------------------------------------
Info "在新窗口启动 Python AI 服务（端口 $PY_PORT）..."
$pyCmd = @"
`$env:LLM_MODE='$($env:LLM_MODE)'
`$env:MILVUS_HOST='localhost'
`$env:MILVUS_PORT='19530'
cd '$PY_DIR'
& '$venvPy' -m uvicorn app.main:app --host 0.0.0.0 --port $PY_PORT
"@
Start-Process powershell -ArgumentList "-NoExit", "-Command", $pyCmd

Info "等待 Python 服务健康检查（/healthz）..."
$pyOk = $false
foreach ($i in 1..30) {
    try {
        $r = Invoke-RestMethod -Uri "$AI_BASE/healthz" -TimeoutSec 2
        if ($r.status -eq "ok") { $pyOk = $true; break }
    } catch { Start-Sleep -Seconds 2 }
}
if (-not $pyOk) { Warn "Python 服务 30s 内未通过健康检查，请查看其窗口日志。" }
else { Ok "Python AI 服务已就绪：$AI_BASE" }

# ---------------------------------------------------------------
# 5. 启动 Java 网关（新窗口，端口 8080）
# ---------------------------------------------------------------
Info "在新窗口启动 Java 网关（端口 $JAVA_PORT，AI_BASE_URL=$AI_BASE）..."
$javaCmd = @"
`$env:AI_BASE_URL='$AI_BASE'
cd '$JAVA_DIR'
mvn spring-boot:run
"@
Start-Process powershell -ArgumentList "-NoExit", "-Command", $javaCmd

Info "等待 Java 网关启动（端口 $JAVA_PORT）..."
$javaUp = $false
foreach ($i in 1..60) {
    try {
        $c = New-Object System.Net.Sockets.TcpClient
        $c.Connect("127.0.0.1", $JAVA_PORT)
        $c.Close()
        $javaUp = $true
        break
    } catch { Start-Sleep -Seconds 2 }
}
if (-not $javaUp) { Warn "Java 网关 120s 内未监听 $JAVA_PORT，首次编译较慢，请稍候并查看其窗口日志。" }
else { Ok "Java 网关已就绪" }

# ---------------------------------------------------------------
# 6. 完成，打开浏览器
# ---------------------------------------------------------------
Write-Host ""
Ok "全部启动完成！"
Write-Host "  聊天页:   http://localhost:$JAVA_PORT/" -ForegroundColor Green
Write-Host "  Python:   $AI_BASE  (健康检查 $AI_BASE/healthz)" -ForegroundColor Green
Write-Host ""
Write-Host "提示：Python 与 Java 各自在独立窗口运行，关闭对应窗口即停止服务；" -ForegroundColor DarkGray
Write-Host "      Milvus 用 'cd deploy; docker compose down' 停止。" -ForegroundColor DarkGray

Start-Process "http://localhost:$JAVA_PORT/"
