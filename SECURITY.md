# Security

Honeyclone is a security research tool. This repository contains **no real
malware**: every trap in the trials (`*_trial.py`) is harmless. It reads an
invented secret and "sends" it only to reserved test addresses (192.0.2.x,
198.51.100.x, example domains) that exist nowhere. Real malware samples used
during development were only ever opened inside the sealed machine and are not
part of this repository.

The GitHub workflow in `.github/workflows/ci.yml` tests Honeyclone itself. The
action in `action.yml` tests the repository that uses it, on that repository's
own runner.

To report a weakness (a way out of the sealed machine, a way to hide from it,
a false verdict), open a GitHub security advisory on this repository
("Security" tab, "Report a vulnerability"). Please do not open a public issue
for a way out of the machine.
