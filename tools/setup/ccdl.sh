# C/C++ tools for the machine, from the Ubuntu archive, unpacked in ~/tools/ccroot (no root needed)
set -e
mkdir -p ~/tools/ccdl && cd ~/tools/ccdl
pk=$(apt-cache depends --recurse --no-recommends --no-suggests --no-conflicts --no-breaks --no-replaces --no-enhances build-essential make cmake 2>/dev/null | grep "^\w" | sort -u | grep -v -E "^(perl|perl-modules-5.38|libperl5.38t64|perl-base|dpkg|dpkg-dev|libdpkg-perl|init-system-helpers|procps|libproc2-0|libsystemd0|tar|bzip2|xz-utils|patch|guile-3.0-libs|make-guile|libgc1)$")
apt-get download $pk > ~/tools/ccdl.log 2>&1 || { tail -5 ~/tools/ccdl.log; exit 1; }
ls *.deb | wc -l; du -sh .
rm -rf ~/tools/ccroot && mkdir ~/tools/ccroot
for d in *.deb; do dpkg-deb -x "$d" ~/tools/ccroot; done
du -sh ~/tools/ccroot; ls ~/tools/ccroot/usr/bin | grep -E "^(gcc|g\+\+|make|cmake|cc|c\+\+|as|ld)$"
echo "#### done"
