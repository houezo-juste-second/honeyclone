# Honeyclone git guard for PowerShell on Windows: `git clone <link>` is tested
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
    } else {
        & git.exe @args
    }
}
