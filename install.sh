#!/bin/sh
# Honeyclone, in one command (Linux, or WSL 2 on Windows):
#   curl -fsSL https://raw.githubusercontent.com/houezo-juste-second/honeyclone/main/install.sh | sh
# Gets Honeyclone into ~/honeyclone (or updates it), prepares the sealed machine
# and turns every guard on (git, npm, pip, cargo ...). Nothing runs as root.
# HC_DIR=/other/place changes the folder; HC_NO_GUARDS=1 leaves the guards off.
set -eu
DIR="${HC_DIR:-$HOME/honeyclone}"
REPO="https://github.com/houezo-juste-second/honeyclone"

need() { command -v "$1" >/dev/null 2>&1 || { echo "Honeyclone needs $1: $2"; exit 1; }; }
need git "sudo apt install git"
need python3 "sudo apt install python3"

if [ -d "$DIR/.git" ]; then
  echo "Updating Honeyclone in $DIR"
  git -C "$DIR" pull --ff-only --quiet
else
  echo "Getting Honeyclone into $DIR"
  git clone --quiet "$REPO" "$DIR"
fi

cd "$DIR"
if [ "${HC_NO_GUARDS:-}" = 1 ]; then
  python3 honeyclone.py setup || python3 honeyclone.py setup --build
else
  # a machine published with Honeyclone is downloaded; none yet: it is built here (a few minutes)
  python3 honeyclone.py setup --guards || python3 honeyclone.py setup --build --guards
fi
python3 honeyclone.py status
echo "Open a new terminal: git clone, npm install, pip install ... are now tested first."
