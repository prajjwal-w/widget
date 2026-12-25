# Installs Agent Dock for this Windows user. Run it as the page shows:
#   $u='https://<the page>'; irm "$u/install.ps1" | iex
& {
  $ProgressPreference = 'SilentlyContinue'
  [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor 3072
  $site = "$u".TrimEnd('/')
  if (-not $site) { Write-Host 'Copy the whole command from the install page and run it again.'; return }

  function Find-Python {
    $places = 'py', 'python', "$env:LOCALAPPDATA\Programs\Python\Launcher\py.exe"
    $places += @(Get-ChildItem "$env:LOCALAPPDATA\Programs\Python\Python3*\python.exe" -ErrorAction SilentlyContinue | ForEach-Object FullName)
    foreach ($p in $places) {
      if (-not (Get-Command $p -ErrorAction SilentlyContinue)) { continue }
      $exe = try { & $p -c 'import sys,tkinter;sys.version_info<(3,9) and sys.exit(1);print(sys.executable)' 2>$null } catch { }
      if ($LASTEXITCODE -eq 0 -and $exe) { return "$exe" }
    }
  }

  $python = Find-Python
  if (-not $python) {
    Write-Host 'The widget needs Python 3.9 or newer with tcl/tk, and none was found.'
    if ((Get-Command winget -ErrorAction SilentlyContinue) -and (Read-Host 'Install Python 3.13 now? (y/n)') -eq 'y') {
      winget install --exact --id Python.Python.3.13 --scope user | Out-Host
      $python = Find-Python
    }
    if (-not $python) { Write-Host 'Install Python from https://www.python.org/downloads/ and run this command again.'; return }
  }

  $dir = Join-Path $HOME 'agent-dock'
  Write-Host "Downloading to $dir"
  try {
    New-Item -ItemType Directory -Force "$dir\logos" -ErrorAction Stop | Out-Null
    $get = { param($from, $to) Invoke-WebRequest "$site/files/$from" -OutFile $to -UseBasicParsing -ErrorAction Stop }
    & $get 'logos.txt' "$dir\logos.txt"
    foreach ($l in Get-Content "$dir\logos.txt") { if ($l) { & $get "logos/$l.png" "$dir\logos\$l.png" } }
    Remove-Item "$dir\logos.txt"
    & $get 'dream.txt' "$dir\dream.html"
    & $get 'agent_dock.txt' "$dir\agent_dock.new"
    Move-Item -Force "$dir\agent_dock.new" "$dir\agent_dock.py"
  } catch { Write-Host "The download failed: $($_.Exception.Message)"; return }

  & $python "$dir\agent_dock.py" --install | Out-Host
  if ($LASTEXITCODE -ne 0) { Write-Host 'The Desktop icon was not made. See the message above.'; return }
  Start-Process (Join-Path (Split-Path $python) 'pythonw.exe') "`"$dir\agent_dock.py`""
  Write-Host 'The widget is opening. If an older one is open, close it with x and use the Desktop icon.'
}
