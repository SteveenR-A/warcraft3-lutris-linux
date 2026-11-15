# AI Installer Guide / Guía de Instalación para Agentes IA

Use this runbook when an AI coding agent is asked to install, repair, or audit **Warcraft III** and/or **W3Champions** on a user's Linux machine with **Lutris**.

---

## Phase 1 — Preflight Checks (Read-Only)

Run these checks before changing anything:

1. **Check running processes:**
   ```bash
   pgrep -af "lutris|Warcraft|Battle\.net|W3Champions|wineserver|umu-run" || true
   ```
   - If `lutris` or any Wine/Proton process is running, **stop** and ask the user to close them before modifying `pga.db` or prefix files.
2. **Inspect system capabilities:**
   - `python3 --version` (need 3.10+)
   - `command -v lutris umu-run vulkaninfo`
   - `ls -la /sys/class/drm/card*/device/vendor` (detect hybrid iGPU + dGPU: `0x8086` Intel, `0x1002` AMD, `0x10de` NVIDIA)
   - `df -h <target_base_dir>` (ensure sufficient disk space: ~35 GiB for game + ~2–4 GiB per prefix/runner; symlink avoids doubling the ~33 GiB game folder)
3. **Discover existing installs before creating new ones:**
   - Check `lutris -l` and `~/.local/share/lutris/games/*.yml`
   - Check if the user already has a `Program Files (x86)/Warcraft III` folder so `--existing-wc3-dir` can reuse it via symlink.

---

## Phase 2 — Dry-Run & Execution

1. Run a dry-run first and review planned paths with the user:
   ```bash
   python3 wc3_lutris.py --non-interactive --mode <both|wc3-only|w3c-only> \
     --base-dir <BASE_DIR> [--existing-wc3-dir <WC3_DIR>] --dry-run
   ```
2. Execute after confirmation (pass `--download-installers` to also fetch `Battle.net-Setup.exe` and `w3champions-Setup-1.5.6.exe`; pass `--no-init-prefixes` only if prefixes are already initialized and you want to skip `wineboot -u`):
   ```bash
   python3 wc3_lutris.py --non-interactive --mode <both|wc3-only|w3c-only> \
     --base-dir <BASE_DIR> [--existing-wc3-dir <WC3_DIR>] [--download-installers]
   ```
3. On a fresh host without existing `Battle.net.exe` / `W3Champions.exe`, run the printed `wine` / `umu-run` installer commands (or launch the installers via Lutris) into the initialized prefixes so the user can sign into Battle.net and complete game/client setup.

---

## Phase 3 — Post-Install Verification Checklist

Do **not** claim an installation works without verifying the relevant checks:

1. **Lutris DB & YAMLs:**
   - `lutris -l` shows the expected entries (`warcraft-iii-lutris`, `battlenet-w3c-lutris`, and/or `w3champions-ge-lutris`).
   - Proton YAML (`w3champions-ge-lutris.yml`) must **not** contain `dxvk_version`, `vkd3d_version`, or `Desktop: true`.
2. **Soda 88-byte `crypt32.dll` ABI (when `wc3-only` or `both`):**
   - Confirm `sha256sum` of `<soda_runner>/lib/wine/x86_64-windows/crypt32.dll` equals `50d8026f4e9d868f0207917b3f84e73812b81822952ccbbac03c8f2290cf7523`.
   - Optionally compile [tools/cert-probe.c](../tools/cert-probe.c) with mingw (`x86_64-w64-mingw32-gcc`) and verify exit code `0` (`64`, `80`, `88` accepted; `96` rejected `E_INVALIDARG`).
   - If the prefix already existed before patching the runner, confirm `<soda_prefix>/drive_c/windows/system32/crypt32.dll` matches the patched hash (or copy it over if not a symlink).
3. **Symlink & container visibility (when `both` or `w3c-only`):**
   - Verify `readlink -f "<ge_prefix>/drive_c/Program Files (x86)/Warcraft III"` resolves to the real `Warcraft III` folder.
   - Verify `<ge_prefix>/drive_c/windows/system32/wscript.exe` exists (created by `umu-run wineboot -u`) and `drive_c/users/steamuser` / `drive_c/users/<user>` resolve consistently with `Battle.net.config` (`GameLaunchWindowBehavior = "0"`).
   - Verify `umu-run` (`pressure-vessel`) can see `C:\Program Files (x86)\Warcraft III\_retail_\x86_64\Warcraft III.exe` through that symlink.
4. **Live user validation (after user installs Battle.net/WC3/W3Champions binaries):**
   - Normal Warcraft III: check `<Documents>/Warcraft III/Logs/War3Log.txt` and `<soda_prefix>/drive_c/users/<user>/AppData/Local/Battle.net/BlizzardBrowser/Logs/CEF-*.log` (no 6 GPU crashes; `Browser-*.log` shows `first page load completed`).
   - W3Champions: check `<ge_prefix>/drive_c/users/<steamuser_or_user>/W3Champions/logs/w3champions.*.log` for `GameLaunched`, `GameReady`, and `LAN Test successful` (no `E3000` / `VerifyJob` failure).

---

## Phase 4 — Rollback & Safety

- Backups of `pga.db` and prior YAMLs live under `<base_dir>/setup-backup/<timestamp>/`.
- Pre-patch `crypt32.dll` is saved alongside as `crypt32.dll.before-certfix`.
- Pre-edit `user.reg` and `Battle.net.config` are saved as `.reg.bak` / `.config.bak`.
- If troubleshooting Hyprland focus or tiling issues, inspect [templates/hyprland-rules.lua](../templates/hyprland-rules.lua) or [templates/hyprland-rules.conf](../templates/hyprland-rules.conf), and only edit the user's Hyprland config after checking its validation command (`Hyprland --verify-config`).
