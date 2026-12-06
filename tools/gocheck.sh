d=$(mktemp -d); cd "$d"; echo "d=$d"
env -i PATH=$HOME/tools/go/bin:/usr/bin:/bin HOME=$HOME GOCACHE=$d/c CGO_ENABLED=0 GOTOOLCHAIN=local GOFLAGS=-mod=mod go build flag; echo rc=$?
cd ~/brt2; env -i PATH=$HOME/tools/go/bin:/usr/bin:/bin HOME=$HOME GOCACHE=$d/c CGO_ENABLED=0 GOTOOLCHAIN=local GOFLAGS=-mod=mod go build flag; echo rc2=$?
