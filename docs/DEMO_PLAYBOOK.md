# CiMP Live Demo Playbook & Troubleshooting Card

One-page presenter script for demonstrating CMP 170HX voltage-glitch unlocking and A100 conversion live, plus a quick-reference recovery card when bench networking, power control, or hardware misbehaves.

## 1. Pre-Flight (5 Minutes Before the Room Opens)

1. **Router DHCP reservation:** Reserve one fixed LAN IP (for example `<bench-ip>` / `192.0.2.10`) for the bench's permanent onboard NIC MAC so power cycles never drift the bench IP.
2. **Terminal size:** Open Windows Terminal (or double-click `cimp.cmd`) at **`120x40`** or larger.
3. **Verify the live bench (read-only):**
   ```bash
   ./cimp --profile <profile> config --test
   ```
   Confirm `ssh to the bench`, `bench identity`, `Pico port`, `bench python`, and `nvidia/nouveau absent` are all `PASS`.
4. **Clone inside WSL (Windows laptops):** Clone directly into WSL (`git clone https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools.git ~/cimp`) rather than `/mnt/c/...` with Git for Windows `core.autocrlf=true`. Launch from Windows with a shortcut running `wsl.exe --cd ~/cimp -- ./cimp demo --open-browser` (or `wsl.exe --cd ~/cimp -- ./cimp start`), or double-click `cimp.cmd` for a Windows-drive checkout.
5. **Have the offline fallback ready:** Run `./cimp demo --open-browser` (or `cimp.cmd demo`) to show the complete offline `SIMULATED EXAMPLE` in the real TUI + Windows browser Observer with zero hardware dependencies.

---

## 2. One-Page Live Demo Flow (~10 Minutes)

| Step | What to run | What to show the audience |
|---|---|---|
| **1. Safe Offline Walkthrough** | `./cimp demo --open-browser` (or `cimp.cmd demo`) | Real TUI (`SIMULATED EXAMPLE` banner on every screen) + live Observer web dashboard synced across 5 scenes (`[N]` Next: Intake -> Hunt -> Goldilocks Hold -> Guarded 15-Row Green Core Burn -> Cold Verify & 80 GiB HBM `VERIFIED_CLEAN_80GB`). |
| **2. Guided Bench Setup** | `./cimp setup` | Live LAN scan, explicit SSH host-key SHA256 confirmation, WoL/IPMI/manual selection, DHCP reservation tip, read-only MAC/Pico/BMC auto-fill, `0600` password files, and automatic `config --test`. |
| **3. Live Card Inspection** | `./cimp --profile <profile> start` | Stage 1 `[R]` Cold Snapshot: real 512-row fuse X-Ray showing the stock CMP 170HX (`70 SM` active, `8 GB`, PCIe Gen1) and what this card can reach (`80 GB`, Gen4, and its own SM ceiling, usually 106 to 128). The console shows this same card as `SM 74` and `64 GB`: that is what a software unlock alone can reach. |
| **4. Plan & Safety Gates** | Stage 2 -> Stage 3 `[L]` Lock | Interactive Green / Yellow / Red feature selection, `ffcheck` replay validation, row-budget calculation, and immutable SHA-256 plan locking. |
| **5. Live Glitch Hunt** | Stage 4 `[G]` (typed `HUNT`) + `./cimp observe --open` (close the demo first: both use port 8766) | Adaptive trough hunter sweeping slow-edge voltages (`388 -> 381 -> 375 mV`) while Observer plots live shots, temperatures, and DSOV-0 hold progress. |
| **6. Guarded Burn & Verify (Optional, Permanent)** | Stage 5 `[R]` -> Stage 6 `[B]` / `[A]` -> Stage 7 `[C]` `[V]` | Optional and permanent. Only run a live burn if a finished 80 GB card is already known to boot in that motherboard, because the larger BAR can stop some boards from booting. Otherwise stop at the hold and show the simulated burn in `./cimp demo --open-browser`. On a verified board: explicit human confirmation words (`BURN <n>`, `GO <row>` or `BURN ALL`), mandatory cold power-cycle verification (`boot_id` change), and Stage 7 Media/ECC + HBM verification. |

---

## 3. When It Goes Wrong (Quick-Reference Card)

### Travel Router / hAP LAN Issues
- **Bench moved to a new DHCP IP after reboot:** `cimp cycle` checks the bench's known permanent MAC and pinned SSH host key while waiting, prints the new IP, and offers to save it (never accepting a different host key silently). You can also run `./cimp --profile <profile> config --find-bench`.
- **Prevent future moves:** Add a static DHCP lease on the travel router (hAP) binding `<bench-ip>` to the bench's permanent onboard NIC MAC shown by `./cimp setup` or `./cimp config --show`.
- **WSL cannot reach the travel LAN:** Confirm WSL2 uses mirrored networking (`networkingMode=mirrored` in `%USERPROFILE%\.wslconfig`), check `ip -4 addr` inside WSL, and verify Windows Firewall allows Private network traffic on the travel adapter.

### VPN Routes Blocking Local LAN
- **Symptom:** Bench pings or SSH time out as soon as a corporate/home VPN connects, or WoL packets disappear down the VPN tunnel.
- **Fix:** Disconnect full-tunnel VPN during the local bench demo, or add a split-tunnel route for the travel LAN subnet so local ARP, SSH, and UDP broadcast ports 7/9 stay on the local ethernet/Wi-Fi adapter.
- **Verify:** `ip route get <bench-ip>` inside WSL must point out the local LAN interface, not `wg*` or `tun*`.

### Wake-on-LAN (WoL) Fails to Wake Bench
- **Check BIOS/NIC first:** Confirm PCIe/LAN wake is enabled in motherboard BIOS (ErP/Deep Sleep OFF) and on the bench Linux OS: `ethtool <iface> | grep Wake-on` must show `Wake-on: g`.
- **Check broadcast address:** Set `wol_broadcast` to the travel LAN's `/24` directed broadcast (not only `255.255.255.255`) via `./cimp --profile <profile> config --set wol_broadcast=<subnet-broadcast>`.
- **WSL WoL sanity check:** Confirm Windows NIC driver has "Wake on Magic Packet" enabled and Windows Firewall allows outbound UDP ports 7 and 9.
- **Bench did not wake during `./cimp cycle`:** Check the bench power LED and Ethernet link light, press the bench power button manually, and answer `Y` at the "Keep waiting" prompt so the cold-cycle receipt is recorded without losing state.
- **Instant fallback:** Switch the profile to manual power without losing identity checks: `./cimp --profile <profile> config --set power=manual`, then press the physical bench power button when prompted.

### Pico Missing on Bench (`/dev/ttyACM0` Not Found)
- **Check USB enumeration on bench:** Run `ls -la /dev/serial/by-id/ /dev/ttyACM*` and `dmesg | tail -n 20`.
- **If Pico shows as `RPI-RP2` / `RP2350` mass storage:** It booted in BOOTSEL mode; replug USB without holding BOOTSEL, or flash firmware cleanly with `./cimp pico flash`.
- **Device number shifted (`/dev/ttyACM0` -> `/dev/ttyACM1`):** Point `pico_port` at the stable `/dev/serial/by-id/...` symlink (auto-detected by `./cimp setup`) so USB re-enumeration never breaks the profile.
- **Probe safety reminder:** Power the card OFF or lift voltage-glitch needles before unplugging or reflashing the Pico.

### After a Hold: Before the Next Card or Before Switching Off
- **This is only for a hold that was never burned.** If a burn was started on this card, follow the screen instead: `KEEP THE POWER ON` means no power cycle yet.
- **CiMP remembers a hold until it has power-cycled the bench itself.** Until then it refuses to read another card or to open 10 GB mode, even if the bench was switched off in between.
- **Fix:** With the bench on, press `[7]`, then `[C]`, type `DISCARD HOLD` and wait for `COLD CYCLE VERIFIED` (about two minutes).

### No Goldilocks Hold During Live Hunt
- **Check the 3 fast causes:**
  1. **Probe setup changed since the rehearsal:** Keep the NVVDD lead and the `[T]` probe mode exactly as they were when it last worked. Adding or removing the lead can shift the crash point by 30 to 70 mV. Stop the hunt and power the bench off before touching any lead.
  2. **Card too cold or too hot:** The first shot waits until the card is inside the start band of the profile (default 39.5 to 40.6 C), for up to 15 minutes. Slow the fan if the card is too cold; add air if it is too hot.
  3. **Stall hold (`STALL DSOV0 HELD`):** A DSOV-0 frame held while GFW is stalled is NOT a ready-to-burn normal Goldilocks hold; cold-cycle and continue hunting rather than attempting to burn on a stalled GFW.
- **Switch smoothly to offline replay if room time is tight:** Press `[P]` in Stage 4 (or `touch <run_dir>/STOP`) so the hunt stops after the current boot, then run `./cimp demo --open-browser` (`[N]` to jump straight to Hold, Burn, and A100 Verify) so the audience still sees the entire end-to-end flow cleanly.
