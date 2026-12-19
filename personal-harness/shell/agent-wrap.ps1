# Bọc agy, codex, grok. Gọi đúng file exe đã lưu để không tự gọi lại hàm này.
function Get-PersonalHarnessBin {
    $root = Split-Path $PSScriptRoot -Parent
    $path = Join-Path $root "data\binaries.json"
    return Get-Content -Raw -Path $path | ConvertFrom-Json
}

function Invoke-PersonalHarnessAgent {
    param(
        [string]$Name,
        [string]$Exe,
        [object[]]$UserArgs
    )
    if (-not $UserArgs) { $UserArgs = @() }
    $head = ""
    if ($UserArgs.Count -gt 0) { $head = [string]$UserArgs[0] }
    if ($head -in @("--help", "--version", "-h", "-V", "help")) {
        & $Exe @UserArgs
        $global:LASTEXITCODE = $LASTEXITCODE
        return
    }
    $extra = @()
    $follow = $head -notin @("debug", "features", "login", "logout", "update", "mcp", "plugin", "doctor", "completion")
    $root = Split-Path $PSScriptRoot -Parent
    $py = (Get-PersonalHarnessBin).python
    $oldPythonPath = $env:PYTHONPATH
    $env:PYTHONPATH = $root
    try {
        $raw = & $py -m personal_harness launch --agent $Name --cwd (Get-Location).Path 2>$null
        if ($LASTEXITCODE -eq 0 -and $raw) {
            $plan = $raw | ConvertFrom-Json
            if ($plan.extra) { $extra = @($plan.extra) }
        }
    } catch {
        $extra = @()
    } finally {
        $env:PYTHONPATH = $oldPythonPath
    }
    & $Exe @extra @UserArgs
    $code = $LASTEXITCODE
    if ($follow) {
        $root = Split-Path $PSScriptRoot -Parent
        $py = (Get-PersonalHarnessBin).python
        Start-Process -WindowStyle Hidden -FilePath $py -ArgumentList @("-m", "personal_harness", "tick") -WorkingDirectory $root | Out-Null
    }
    $global:LASTEXITCODE = $code
}

function agy {
    Invoke-PersonalHarnessAgent -Name "agy" -Exe (Get-PersonalHarnessBin).agy -UserArgs $args
}
function codex {
    Invoke-PersonalHarnessAgent -Name "codex" -Exe (Get-PersonalHarnessBin).codex -UserArgs $args
}
function grok {
    Invoke-PersonalHarnessAgent -Name "grok" -Exe (Get-PersonalHarnessBin).grok -UserArgs $args
}
