param(
  [switch]$Scheduled
)
Set-Location 'E:\TuanNM\harness2\personal-harness'
$env:PYTHONUNBUFFERED = '1'
$env:PYTHONPATH = (Get-Location).Path
if ($Scheduled) {
  $env:PERSONAL_HARNESS_SCHEDULED = '1'
}
$py = $env:PERSONAL_HARNESS_PYTHON
if (-not $py) {
  $venv = Join-Path (Get-Location) '.venv\Scripts\python.exe'
  if (Test-Path $venv) { $py = $venv }
}
if (-not $py) {
  $launcher = Get-Command py -ErrorAction SilentlyContinue
  if ($launcher) {
    $py = & py -3 -c "import sys; print(sys.executable)"
  }
}
if (-not $py) {
  $cmd = Get-Command python -ErrorAction SilentlyContinue
  if ($cmd) { $py = $cmd.Source }
}
if (-not $py) {
  Write-Error 'Không tìm thấy Python. Đặt PERSONAL_HARNESS_PYTHON.'
  exit 1
}
$tickArgs = @('-m', 'personal_harness', 'tick')
if ($Scheduled) { $tickArgs += '--quiet' }
if ($Scheduled) {
  # python.exe là ứng dụng console; Start-Process Hidden tránh cửa sổ đen.
  $proc = Start-Process -FilePath $py -ArgumentList '-m personal_harness tick --quiet' -WorkingDirectory (Get-Location) -WindowStyle Hidden -PassThru
  $proc.WaitForExit()
  exit $proc.ExitCode
}
& $py @tickArgs
exit $LASTEXITCODE
