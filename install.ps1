# Honeyclone on Windows, in one command (PowerShell):
#   irm https://raw.githubusercontent.com/houezo-juste-second/honeyclone/main/install.ps1 | iex
#
# With WSL 2: Honeyclone is set up there (the sealed machine) and in Windows (the guards).
# Without WSL: light mode (known malware, Gno alerts, the code read; nothing runs),
#   and how to get WSL for the full test.
# It asks before it adds one line to your PowerShell profile. Nothing runs as administrator.
# $env:HC_DIR chooses the folder (default: $HOME\honeyclone).
# Everything runs inside this block: its settings do not stay in your session, and
# 'return' ends the installer without closing your PowerShell.
& {
    $ErrorActionPreference = "Stop"
    $Dir = if ($env:HC_DIR) { $env:HC_DIR } else { Join-Path $HOME "honeyclone" }
    $Repo = "https://github.com/houezo-juste-second/honeyclone"

    function Need($cmd, $how) {
        if (Get-Command $cmd -CommandType Application -ErrorAction SilentlyContinue) { return $true }
        Write-Host "Honeyclone needs $cmd. $how"; return $false
    }
    if (-not (Need git.exe "Get it from https://git-scm.com/download/win")) { return }

    if (Test-Path (Join-Path $Dir ".git")) {
        Write-Host "Updating Honeyclone in $Dir"
        git.exe -C $Dir pull --ff-only --quiet
    } else {
        Write-Host "Getting Honeyclone into $Dir"
        git.exe clone --quiet $Repo $Dir
    }

    $wsl = Get-Command wsl.exe -CommandType Application -ErrorAction SilentlyContinue
    $distro = if ($env:HONEYCLONE_DISTRO) { $env:HONEYCLONE_DISTRO } else { "Ubuntu" }
    $haveDistro = $false
    if ($wsl) {
        $names = (wsl.exe -l -q 2>$null) -join "`n" -replace "`0", ""
        $haveDistro = $names -match "(?m)^\s*$([regex]::Escape($distro))\s*$"
    }

    if ($haveDistro) {
        Write-Host "WSL ($distro) found: setting up the sealed machine there."
        $inside = (wsl.exe -d $distro --exec wslpath -a ($Dir -replace "\\", "/")).Trim()
        wsl.exe -d $distro --cd $inside --exec sh -c "python3 honeyclone.py setup --guards || python3 honeyclone.py setup --build --guards"
    } else {
        if (-not (Need python.exe "Get it from https://www.python.org/downloads/ (light mode runs with Python for Windows)")) { return }
        Write-Host ""
        Write-Host "No WSL here: Honeyclone works in light mode (known malware, Gno alerts, the code read; nothing runs)."
        Write-Host "For the full test in the sealed machine, install WSL once (administrator PowerShell, then restart):"
        Write-Host "    wsl --install -d Ubuntu"
        Write-Host "and run this installer again."
    }

    $line = ". `"$($Dir -replace '\\', '/')/tools/guard/git-guard.ps1`""
    $profileText = if (Test-Path $PROFILE) { Get-Content $PROFILE -Raw } else { "" }
    if ($profileText -and $profileText.Contains("tools/guard/git-guard.ps1")) {
        Write-Host "Your PowerShell profile already loads the guards."
    } else {
        Write-Host ""
        Write-Host "To test git clone, npm install, pip install ... first in every PowerShell, this line goes in your profile ($PROFILE):"
        Write-Host "    $line"
        $yes = (Read-Host "Add it now? [y/N]") -match '^(y|yes|o|oui)$'
        if ($yes) {
            New-Item -ItemType Directory -Force (Split-Path $PROFILE) | Out-Null
            Add-Content -Path $PROFILE -Value "`n# Honeyclone: code from strangers is tested before it runs`n$line"
            Write-Host "Added. Open a new PowerShell."
        } else {
            Write-Host "Not added. You can add the line yourself later."
        }
    }
}
