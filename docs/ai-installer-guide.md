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
2. **Run built-in read-only diagnostics:**
   ```bash
   python3 wc3_lutris.py --doctor
   ```
   This reports OS/kernel, `/dev/ntsync`, GPU topology (hybrid vs single), installed runners (including `crypt32.dll` SHA-256), WebView2 runtime presence, `Battle.net.config`, `Uninstall\Warcraft III` registry presence (FLO path resolution), and Lutris YAML validity.
3. **Discover existing installs before creating new ones:**
   - Check `lutris -l` and `~/.local/share/lutris/games/*.yml`
   - Check if the user already has a `Program Files (x86)/Warcraft III` folder so `--existing-wc3-dir` can reuse it via symlink.
   - Check disk space (`df -h <target_base_dir>`): ~35 GiB for game + ~2–4 GiB per prefix/runner.

---

## Phase 2 — Dry-Run & Execution

Choose the mode matching the user's goal:
- `w3c-only`: Single `GE-Proton11-7-W3C-2` prefix (standalone or symlinked with `--existing-wc3-dir`). Simplest starting point.
- `both`: Dual-prefix (`soda-11.0-10-wc3-certfix` for normal WC3 + `GE-Proton11-7-W3C-2` for W3Champions) sharing 1 game directory via symlink. Use when normal WC3 hangs at the lion gates under Proton.
- `wc3-only`: Normal Warcraft III only (`soda-11.0-10-wc3-certfix`).

1. Run a dry-run first and review planned paths with the user:
   ```bash
   python3 wc3_lutris.py --non-interactive --mode <w3c-only|both|wc3-only> \
     --base-dir <BASE_DIR> [--existing-wc3-dir <WC3_DIR>] --download-installers --dry-run
   ```
2. Execute after confirmation (pass `--download-installers` to fetch `Battle.net-Setup.exe`, `MicrosoftEdgeWebView2RuntimeInstallerX64.exe`, and `W3Champions_latest_x64_en-US.msi` from `https://update-service.w3champions.com/api/launcher-e`; pass `--no-init-prefixes` only if prefixes are already initialized):
   ```bash
   python3 wc3_lutris.py --non-interactive --mode <w3c-only|both|wc3-only> \
     --base-dir <BASE_DIR> [--existing-wc3-dir <WC3_DIR>] --download-installers
   ```
3. On a fresh host without existing binaries, run the printed `wine` / `umu-run` installer commands (or pass `--run-installers`):
   - **Order inside GE-Proton prefix:** `MicrosoftEdgeWebView2RuntimeInstallerX64.exe` -> `Battle.net-Setup.exe` -> `msiexec /i W3Champions_latest_x64_en-US.msi`.
   - When `Warcraft III` is symlinked into the GE prefix, instruct the user to open `Battle.net (GE-W3C)` and click **"Locate the game"** -> `C:\Program Files (x86)\Warcraft III` so `Uninstall\Warcraft III` and `product.db` are registered for `tauri_plugin_flo`.

---

## Phase 3 — Post-Install Verification Checklist

Do **not** claim an installation works without verifying the relevant checks:

1. **Automated read-only verification:**
   ```bash
   python3 wc3_lutris.py --doctor --base-dir <BASE_DIR>
   ```
   Confirm `0 failure(s)` (or explain any remaining expected pre-login items).
2. **Lutris DB & YAMLs:**
   - `lutris -l` shows the expected entries (`w3champions-ge-lutris`, `battlenet-ge-w3c-lutris`, and if applicable `warcraft-iii-lutris`, `battlenet-w3c-lutris`).
   - Proton YAMLs must **not** contain `dxvk_version`, `vkd3d_version`, or `Desktop: true`.
   - Single-GPU NVIDIA systems must **not** have `__GLX_VENDOR_LIBRARY_NAME: mesa` set.
3. **Soda 88-byte `crypt32.dll` ABI (when `wc3-only` or `both`):**
   - Confirm `sha256sum` of `<soda_runner>/lib/wine/x86_64-windows/crypt32.dll` equals `50d8026f4e9d868f0207917b3f84e73812b81822952ccbbac03c8f2290cf7523`.
   - Optionally compile [tools/cert-probe.c](../tools/cert-probe.c) with mingw (`x86_64-w64-mingw32-gcc`) and verify exit code `0`.
4. **GE-Proton W3C prefix checks (when `both` or `w3c-only`):**
   - Verify `EdgeWebView/Application/<version>` is installed, default Windows version is not `win11`, and `msedgewebview2.exe` is `win7`.
   - Verify `Battle.net.config` has `Client.GameLaunchWindowBehavior = "0"`.
   - Verify `system.reg` contains `Software\\Wow6432Node\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\Warcraft III` (`InstallLocation`) so `tauri_plugin_flo` does not fail to resolve Warcraft III.
   - Verify `wscript.exe` exists and `w3champions-lutris.cmd` / `w3champions-launch.vbs` have CRLF endings.
5. **Live user validation (after user signs in):**
   - Normal Warcraft III: check `<Documents>/Warcraft III/Logs/War3Log.txt` and `BlizzardBrowser/Logs/CEF-*.log`.
   - W3Champions: check `<ge_prefix>/drive_c/users/<steamuser_or_user>/W3Champions/logs/w3champions.*.log` for `GameLaunched`, `GameReady`, and `LAN Test successful` (no `E3000`, `E1019`, or `Failed to resolve Warcraft III installation`).

---

## Phase 4 — Rollback & Safety

- Backups of `pga.db` and prior YAMLs live under `<base_dir>/setup-backup/<timestamp>/`.
- Pre-patch `crypt32.dll` is saved alongside as `crypt32.dll.before-certfix`.
- Pre-edit `user.reg` and `Battle.net.config` are saved as `.reg.bak` / `.config.bak`.
- If troubleshooting Hyprland focus or tiling issues, inspect [templates/hyprland-rules.lua](../templates/hyprland-rules.lua) or [templates/hyprland-rules.conf](../templates/hyprland-rules.conf), and only edit the user's Hyprland config after checking its validation command (`Hyprland --verify-config`).
