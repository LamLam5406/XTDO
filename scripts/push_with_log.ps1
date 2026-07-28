# push_with_log.ps1
# Ghi log Antigravity -> commit session.jsonl -> push lên GitHub
# Cách dùng: powershell -ExecutionPolicy Bypass -File scripts\push_with_log.ps1 -msg "feat: mo ta cong viec"

param(
    [string]$msg = "chore: update ai-log $(Get-Date -Format 'yyyy-MM-dd HH:mm')"
)

$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent

Write-Host "`n[1/3] Ghi log Antigravity vao session.jsonl..." -ForegroundColor Cyan
& "$root\.venv\Scripts\python.exe" "$root\scripts\log_antigravity.py" --auto
if ($LASTEXITCODE -ne 0 -and $LASTEXITCODE -ne $null) {
    Write-Warning "log_antigravity.py co loi nhung van tiep tuc..."
}

Write-Host "`n[2/3] Commit va push len GitHub..." -ForegroundColor Cyan
git -C $root add .
$status = git -C $root status --porcelain
if ($status) {
    git -C $root commit -m $msg
} else {
    Write-Host "  (Khong co file moi de commit)" -ForegroundColor Gray
}
git -C $root push origin VuMinhQuang

Write-Host "`n[3/3] Submit log len server BTC..." -ForegroundColor Cyan
& "$root\.venv\Scripts\python.exe" "$root\scripts\submit_log.py"

Write-Host "`nXong! Log da duoc gui len server." -ForegroundColor Green
