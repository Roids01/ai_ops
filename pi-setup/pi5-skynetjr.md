# Pi 5 — skynetjr

## Hardware
- Raspberry Pi 5 16GB + official Active Cooler
- GeeekPi N04 M.2 HAT (top-mount) + Silicon Power A60 256GB NVMe
- NVMe NOT detected yet: suspect ribbon cable; replacement arriving Tue

## System
- Raspberry Pi OS 64-bit (Debian trixie), kernel 6.18
- Booting from microSD (card had one write error; migrate to NVMe ASAP)
- /boot/firmware/config.txt: dtparam=pciex1
- Thermals: ~38°C idle, ~51°C under 4-core stress-ng (60s)

## Access
- Hostname: skynetjr.local (Wi-Fi, DHCP)
- SSH: key auth from Alex's PC, user roids01
- Raspberry Pi Connect: screen sharing + remote shell
- GitHub: gh auth as Roids01, repo at ~/ai_ops
- tmux installed for agent sessions

## TODO
- [ ] Replace/reseat N04 ribbon; confirm NVMe in lspci/lsblk
- [ ] Clone SD to NVMe, set boot order to NVMe
- [ ] Optional: dtparam=pciex1_gen=3
