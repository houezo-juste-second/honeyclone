# Honeyclone guard for PowerShell on Windows: `git clone <link>` (and npm, below) is tested
# in the sealed machine (in WSL) before anything lands in your folder.
#
#   Turn it on in every new terminal:  add this line to your profile (notepad $PROFILE)
#       . "C:/path/to/honeyclone/tools/guard/git-guard.ps1"
#   Skip it once:  git.exe clone <link>
#   Other WSL distribution than Ubuntu:  $env:HONEYCLONE_DISTRO = "<name>"
#
# Only `git clone` is caught; every other git command goes straight to git.exe.
$global:HoneycloneRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path

function git {
    if ($args.Count -ge 1 -and $args[0] -eq "clone") {
        $distro = if ($env:HONEYCLONE_DISTRO) { $env:HONEYCLONE_DISTRO } else { "Ubuntu" }
        $py = (wsl.exe -d $distro --exec wslpath -a (($global:HoneycloneRoot -replace "\\", "/") + "/honeyclone.py")).Trim()
        $rest = @($args | Select-Object -Skip 1)
        # $env:BR_MACHINES = "1" : one machine at a time (less memory, slower)
        if ($env:BR_MACHINES -and ($env:WSLENV -notmatch "BR_MACHINES")) { $env:WSLENV = (@($env:WSLENV, "BR_MACHINES") | Where-Object { $_ }) -join ":" }
        # The test runs in WSL; the clone itself is made by Git for Windows, in this folder
        wsl.exe -d $distro --cd "$PWD" --exec python3 $py clone --git=git.exe @rest
    } elseif ($args.Count -ge 1 -and ($args[0] -eq "pull" -or $args[0] -eq "merge")) {
        # git pull and git merge: the commits that arrive are tested first when they change files that run code
        $distro = if ($env:HONEYCLONE_DISTRO) { $env:HONEYCLONE_DISTRO } else { "Ubuntu" }
        $py = (wsl.exe -d $distro --exec wslpath -a (($global:HoneycloneRoot -replace "\\", "/") + "/honeyclone.py")).Trim()
        $rest = @($args | Select-Object -Skip 1)
        wsl.exe -d $distro --cd "$PWD" --exec python3 $py $args[0] --git=git.exe @rest
        if ($LASTEXITCODE -ne 0) { return }
        $real = @($args | Where-Object { -not "$_".StartsWith("--hc-") })
        & git.exe @real
    } else {
        & git.exe @args
    }
}

# npm, tested first: install, ci, update, test, start, run ... (npm_guard.py
# decides in WSL; then the real npm of Windows runs, here). Skip it once: npm.cmd ...
# --hc-force runs npm even after CAUGHT; --hc-quick asks for the quick test.
function npm {
    $distro = if ($env:HONEYCLONE_DISTRO) { $env:HONEYCLONE_DISTRO } else { "Ubuntu" }
    $py = (wsl.exe -d $distro --exec wslpath -a (($global:HoneycloneRoot -replace "\\", "/") + "/honeyclone.py")).Trim()
    if ($env:BR_MACHINES -and ($env:WSLENV -notmatch "BR_MACHINES")) { $env:WSLENV = (@($env:WSLENV, "BR_MACHINES") | Where-Object { $_ }) -join ":" }
    wsl.exe -d $distro --cd "$PWD" --exec python3 $py npm @args
    if ($LASTEXITCODE -ne 0) { return }
    $real = @($args | Where-Object { -not "$_".StartsWith("--hc-") })
    & npm.cmd @real
}

# npx, yarn, pnpm, pip, cargo, go, forge and make, tested first (run_guard.py
# decides in WSL; then the real Windows tool runs, here). Skip once: npx.cmd, pip.exe ...
foreach ($tool in "npx", "yarn", "pnpm", "pip", "pip3", "uv", "uvx", "cargo", "go", "forge", "make") {
    Set-Item -Path "function:global:$tool" -Value ([scriptblock]::Create(@"
    `$distro = if (`$env:HONEYCLONE_DISTRO) { `$env:HONEYCLONE_DISTRO } else { "Ubuntu" }
    `$py = (wsl.exe -d `$distro --exec wslpath -a ((`$global:HoneycloneRoot -replace "\\", "/") + "/honeyclone.py")).Trim()
    wsl.exe -d `$distro --cd "`$PWD" --exec python3 `$py guard $tool @args
    if (`$LASTEXITCODE -ne 0) { return }
    `$real = @(`$args | Where-Object { -not "`$_".StartsWith("--hc-") })
    `$exe = Get-Command -CommandType Application "$tool" -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not `$exe) { Write-Host "$tool is not installed on Windows."; return }
    & `$exe.Source @real
"@))
}

# python -m pip: only that use of python goes through Honeyclone; any other python starts at once
foreach ($py in "python", "py") {
    Set-Item -Path "function:global:$py" -Value ([scriptblock]::Create(@"
    `$exe = Get-Command -CommandType Application "$py" -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not `$exe) { Write-Host "$py is not installed on Windows."; return }
    if (`$args.Count -ge 2 -and `$args[0] -eq "-m" -and `$args[1] -eq "pip") {
        `$distro = if (`$env:HONEYCLONE_DISTRO) { `$env:HONEYCLONE_DISTRO } else { "Ubuntu" }
        `$hc = (wsl.exe -d `$distro --exec wslpath -a ((`$global:HoneycloneRoot -replace "\\", "/") + "/honeyclone.py")).Trim()
        `$rest = @(`$args | Select-Object -Skip 2)
        wsl.exe -d `$distro --cd "`$PWD" --exec python3 `$hc guard pip @rest
        if (`$LASTEXITCODE -ne 0) { return }
        `$real = @(`$args | Where-Object { -not "`$_".StartsWith("--hc-") })
        & `$exe.Source @real
    } else {
        & `$exe.Source @args
    }
"@))
}
