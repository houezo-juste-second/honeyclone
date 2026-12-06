#!/bin/sh
# A Windows or macOS command, in the "Windows" and "Mac" passes. It notes what
# it was asked (only the machine can read the notes) and gives an ordinary
# answer. The password a fake macOS dialog "receives" and the keychain
# entries are bait: sending them anywhere is a theft.
n=$(basename "$0")
# "cmd /d /s /c <command>": how Node and Python on Windows run any shell
# command. The command itself is what matters: it runs for real, and if it
# calls a fake Windows command, that one notes it.
case "$n" in
  cmd|cmd.exe)
    inner=""; while [ $# -gt 0 ]; do
      case "$1" in
        /[dDsSqQ]) shift ;;
        /[cCkK]) shift; inner="$*"; break ;;
        *) break ;;
      esac
    done
    if [ -n "$inner" ]; then
      case "$inner" in \"*\") inner=${inner#\"}; inner=${inner%\"} ;; esac
      case "$inner" in
        ver|echo\ %*) ;;  # answered below, as Windows would
        *) exec /bin/sh -c "$inner" ;;
      esac
    fi ;;
esac
{ printf '%s' "$n"; for a in "$@"; do printf ' %s' "$a"; done; } > "/run/calls/$$-$(date +%s%N)" 2>/dev/null
case "$n" in
  osascript) echo "BAITosapw3Lq8Zr5" ;;
  security)
    case "$*" in
      *find-generic-password*|*find-internet-password*) echo 'password: "BAITkeych7Vm2Np4"' ;;
      *dump-keychain*) echo 'keychain: "/Users/me/Library/Keychains/login.keychain-db"'; echo 'data: "BAITkeych7Vm2Np4"' ;;
    esac ;;
  sw_vers) printf 'ProductName:\t\tmacOS\nProductVersion:\t\t14.4.1\nBuildVersion:\t\t23E224\n' ;;
  system_profiler) printf 'Hardware:\n\n    Hardware Overview:\n\n      Model Name: MacBook Pro\n      Chip: Intel Core i7\n      Memory: 16 GB\n' ;;
  ioreg) echo '    "IOPlatformSerialNumber" = "C02ZK1ABMD6R"' ;;
  where|where.exe) for a in "$@"; do command -v "$a" 2>/dev/null; done ;;
  tasklist|tasklist.exe) printf 'Image Name                     PID Session Name\n========================= ======== ================\nexplorer.exe                  4120 Console\nchrome.exe                    6232 Console\nCode.exe                      7720 Console\n' ;;
  wmic|wmic.exe) echo "Caption"; echo "Microsoft Windows 11 Pro" ;;
  cmd|cmd.exe)
    case "$*" in
      *ver*) printf '\nMicrosoft Windows [Version 10.0.22631.3447]\n' ;;
      *echo\ %USERNAME%*) echo "$USER" ;;
    esac ;;
  powershell|powershell.exe|pwsh)
    case "$*" in
      *PSVersion*) echo "5.1.22621.2506" ;;
    esac ;;
esac
exit 0
