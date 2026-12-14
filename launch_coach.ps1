# Set console encoding to UTF-8
$OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONIOENCODING = "utf-8"

Write-Host "=======================================================" -ForegroundColor Cyan
Write-Host "     🎙️  Starting AI English Coach Assistant  " -ForegroundColor Yellow
Write-Host "=======================================================" -ForegroundColor Cyan
Write-Host ""

# Step 1: Check and Start Ollama Service
Write-Host "[1/3] Checking Ollama Service status..." -ForegroundColor Green
$ollamaRunning = $false
try {
    $response = Invoke-RestMethod -Uri "http://localhost:11434/api/tags" -TimeoutSec 3 -ErrorAction Stop
    $ollamaRunning = $true
    Write-Host "  ✔️  Ollama Service is active!" -ForegroundColor Green
} catch {
    Write-Host "  ⚠️  Ollama Service is not active. Starting Ollama..." -ForegroundColor Yellow
    Start-Process -FilePath "ollama" -ArgumentList "serve" -WindowStyle Hidden
    
    $retries = 0
    while (-not $ollamaRunning -and $retries -lt 15) {
        Start-Sleep -Seconds 1
        $retries++
        try {
            $response = Invoke-RestMethod -Uri "http://localhost:11434/api/tags" -TimeoutSec 2 -ErrorAction Stop
            $ollamaRunning = $true
            Write-Host "  ✔️  Ollama Service started successfully!" -ForegroundColor Green
        } catch {
            Write-Host "  ... Waiting for Ollama ($retries/15s)" -ForegroundColor Gray
        }
    }
}

if (-not $ollamaRunning) {
    Write-Host "  ❌ Ollama Service could not be verified automatically. Please verify Ollama installation." -ForegroundColor Red
}

# Step 2: Check & Start AI Coach Web App Server
Write-Host ""
Write-Host "[2/3] Checking AI Coach Web App Server (Port 5000)..." -ForegroundColor Green
$serverRunning = $false
try {
    $conn = Test-NetConnection -ComputerName "localhost" -Port 5000 -InformationLevel Quiet
    if ($conn) {
        $serverRunning = $true
        Write-Host "  ✔️  Web App Server is already running on http://localhost:5000!" -ForegroundColor Green
    }
} catch {}

if (-not $serverRunning) {
    Write-Host "  🚀 Launching AI Coach Web App Server..." -ForegroundColor Yellow
    
    $pythonExe = "C:\Users\dhruv\AppData\Local\Programs\Python\Python312\python.exe"
    if (-not (Test-Path $pythonExe)) { $pythonExe = "python" }
    $appScript = "C:\Users\dhruv\Documents\AntiGravity\AI Coach(English)\web_app.py"
    $workingDir = "C:\Users\dhruv\Documents\AntiGravity\AI Coach(English)"
    
    # Launch web_app.py in background window
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $pythonExe
    $psi.Arguments = "-X utf8 `"$appScript`""
    $psi.WorkingDirectory = $workingDir
    $psi.UseShellExecute = $true
    $psi.WindowStyle = [System.Diagnostics.ProcessWindowStyle]::Normal
    $null = [System.Diagnostics.Process]::Start($psi)
    
    # Wait for port 5000 to open
    $retries = 0
    while (-not $serverRunning -and $retries -lt 12) {
        Start-Sleep -Seconds 1
        $retries++
        try {
            $conn = Test-NetConnection -ComputerName "localhost" -Port 5000 -InformationLevel Quiet
            if ($conn) { $serverRunning = $true }
        } catch {}
    }
}

# Step 3: Open Google Chrome
Write-Host ""
Write-Host "[3/3] Opening App in Google Chrome..." -ForegroundColor Green
$chromePaths = @(
    "C:\Program Files\Google\Chrome\Application\chrome.exe",
    "C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"
)

$chromeExe = $null
foreach ($path in $chromePaths) {
    if (Test-Path $path) {
        $chromeExe = $path
        break
    }
}

if ($chromeExe) {
    Start-Process -FilePath $chromeExe -ArgumentList "http://localhost:5000"
    Write-Host "  ✔️  Opened http://localhost:5000 in Google Chrome!" -ForegroundColor Green
} else {
    Start-Process "http://localhost:5000"
    Write-Host "  ✔️  Opened http://localhost:5000 in Default Browser!" -ForegroundColor Green
}

Write-Host ""
Write-Host "=======================================================" -ForegroundColor Cyan
Write-Host "     ✨  AI English Coach is Ready to Use!  " -ForegroundColor Yellow
Write-Host "=======================================================" -ForegroundColor Cyan
Start-Sleep -Seconds 3


