# Cài lệnh /harness cho Cursor, Claude, Antigravity và ChatGPT/Codex.
# Đường dẫn context lấy từ thư mục harness đang chứa script này.

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$generated = Join-Path $root "data\generated"
$globalFile = Join-Path $generated "global.md"

if (-not (Test-Path -LiteralPath $globalFile)) {
    throw "Thiếu $globalFile. Chạy script trong thư mục personal-harness đã có context."
}

$configPath = Join-Path $root "config.json"
$projects = @("RailwayPatrol", "RUN", "patrol_speaker")
if (Test-Path -LiteralPath $configPath) {
    $config = Get-Content -LiteralPath $configPath -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($config.projects) {
        $projects = @($config.projects.PSObject.Properties.Name)
    }
}

function To-Posix([string]$Path) {
    return ($Path -replace "\\", "/")
}

$lines = @(
    "Đọc đúng một file context rồi làm theo file đó cho phần còn lại của phiên. Không chạy Python. Không đọc context của repo khác.",
    "",
    "Chọn repo theo thứ tự sau. Dừng ở bước đầu tiên khớp được:",
    "",
    "1. Yêu cầu ghi rõ tên repo hoặc đường dẫn chứa tên repo: $($projects -join ', ').",
    "2. Thư mục đang mở nằm trong đúng một repo, tức đường dẫn có đúng một tên repo ở trên.",
    "3. Thư mục đang mở chứa nhiều repo, hoặc không nêu repo: hỏi lại tên repo. Chưa đọc context dự án. Không đoán.",
    "",
    "File context:"
)

foreach ($name in $projects) {
    $file = Join-Path $generated "$name\context.md"
    if (-not (Test-Path -LiteralPath $file)) {
        throw "Thiếu $file"
    }
    $lines += "- ${name}: $(To-Posix $file)"
}
$lines += "- Chỉ quy tắc chung, khi người dùng nói không thuộc các repo trên: $(To-Posix $globalFile)"
$lines += ""
$lines += "Chỉ áp dụng quy tắc đã nằm trong file đã đọc. Mẫu học từ log chưa được chốt thì không biến thành quy tắc."
$lines += ""
$lines += "Nếu đã chọn được repo và sau lệnh còn yêu cầu khác, làm yêu cầu đó sau khi đọc file."
$lines += "Nếu chỉ gọi harness và đã chọn được repo, đọc file, xác nhận repo, rồi dừng."

$body = ($lines -join "`n") + "`n"
$commandText = "# Nạp personal harness`n`n" + $body
$skillText = @"
---
name: harness
description: Nạp context personal harness của đúng repo. Dùng khi người dùng gọi harness, /harness, `$harness, hoặc yêu cầu làm theo harness.
---

# Nạp personal harness

$body
"@

function Write-Utf8([string]$Path, [string]$Text) {
    $dir = Split-Path -Parent $Path
    New-Item -ItemType Directory -Force -Path $dir | Out-Null
    $utf8 = New-Object System.Text.UTF8Encoding $false
    [System.IO.File]::WriteAllText($Path, $Text, $utf8)
}

$homeDir = $env:USERPROFILE
$written = @(
    (Join-Path $homeDir ".cursor\commands\harness.md"),
    (Join-Path $homeDir ".cursor\skills\harness\SKILL.md"),
    (Join-Path $homeDir ".claude\commands\harness.md"),
    (Join-Path $homeDir ".gemini\config\skills\harness\SKILL.md"),
    (Join-Path $homeDir ".gemini\antigravity\global_workflows\harness.md"),
    (Join-Path $homeDir ".agents\skills\harness\SKILL.md"),
    (Join-Path $homeDir ".codex\prompts\harness.md")
)

Write-Utf8 $written[0] $commandText
Write-Utf8 $written[1] $skillText
Write-Utf8 $written[2] $commandText
Write-Utf8 $written[3] $skillText
Write-Utf8 $written[4] $commandText
Write-Utf8 $written[5] $skillText
Write-Utf8 $written[6] ("---`ndescription: Nạp context personal harness của đúng repo.`n---`n`n" + $commandText)

Write-Output "Đã cài /harness. Context lấy từ $(To-Posix $generated)"
foreach ($path in $written) {
    Write-Output $path
}
