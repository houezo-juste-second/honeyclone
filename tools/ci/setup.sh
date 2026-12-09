# Prepares a GitHub runner for the sealed machine, then builds it.
# Needs HC_NODE20 and HC_NODE22 (paths to node). Run from the Honeyclone folder.
set -e
echo 'KERNEL=="kvm", GROUP="kvm", MODE="0666", OPTIONS+="static_node=kvm"' | sudo tee /etc/udev/rules.d/99-kvm4all.rules > /dev/null
sudo udevadm control --reload-rules && sudo udevadm trigger --name-match=kvm
sudo sysctl -q -w kernel.apparmor_restrict_unprivileged_userns=0 || true
sudo apt-get update -q > /dev/null && sudo apt-get install -y -q qemu-system-x86 squashfs-tools file jq > /dev/null
if [ -w /dev/kvm ]; then echo "KVM ready"; else echo "::warning::no KVM on this runner: the machine will be much slower"; fi
HC_KERNEL="$PWD/tools/ci/kernel" python3 vm.py build
