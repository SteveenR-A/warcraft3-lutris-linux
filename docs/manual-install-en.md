# Manual Installation Guide (English): Warcraft III + W3Champions on Lutris

This guide documents how to run **Warcraft III Reforged** and **W3Champions `1.6.27+`** on Linux via **Lutris**:
- **Option A (Simplest — Single Prefix):** `GE-Proton11-7-W3C-2` only (`w3champions-ge/prefix`) for W3Champions + Battle.net (and normal WC3 if your GPU/driver renders the BlizzardBrowser main menu cleanly under Proton).
- **Option B (Dual Prefix, 1 Shared Game Folder):** `soda-11.0-10-wc3-certfix` for normal Warcraft III (fixes `BlizzardBrowser.exe` lion-gate GPU crashes on hybrid GPU / Wayland setups) + `GE-Proton11-7-W3C-2` for W3Champions, sharing a **single ~33 GiB `Warcraft III` directory** via symlink.

---

## 1. Prerequisites

1. **Lutris** (`lutris`) with Wine/DXVK/VKD3D-Proton support.
2. **`umu-launcher`** (`umu-run`) installed (required by Lutris to run `GE-Proton11-7-W3C-2`).
3. **Complete 32-bit & 64-bit Vulkan drivers.** On hybrid GPU laptops (Intel/AMD + NVIDIA), keep **both Vulkan ICDs visible** so launchers stay on the iGPU while the game uses the dGPU.
4. *(Recommended)* Kernel 6.14+ with `/dev/ntsync` active for optimal Wine/Proton sync performance.

> **Important:** Close Lutris completely before editing files inside `~/.local/share/lutris/`.

---

## 2. Download & Prepare Runners

Export a base directory so every command below reuses it (adjust to taste, e.g. `/mnt/Games/...`):
```bash
export BASE="${BASE:-$HOME/Games/warcraft-lutris}"
mkdir -p "$BASE/runners" "$BASE/downloads" ~/.local/share/lutris/runners/wine
```

### A) W3Champions `1.6.27+`: `GE-Proton11-7-W3C-2` (Required for W3Champions)

Built by [`davex32/proton-ge-w3c`](https://github.com/davex32/proton-ge-w3c). Includes Wine patches for `IsProcessInJob` (`E3000`), read-only `.mrdata` (`E1019`), `W3C_SHARED_QUERY=1` stutter elimination, FLO UDP sockets (`IPV6_V6ONLY`/`IP_ECN`), and top-down 64-bit thread stacks (frozen window fix).

```bash
curl -L -o "$BASE/downloads/SHA256SUMS" \
  https://github.com/davex32/proton-ge-w3c/releases/download/GE-Proton11-7-W3C-2/SHA256SUMS
curl -L -o "$BASE/downloads/GE-Proton11-7-W3C.tar.gz" \
  https://github.com/davex32/proton-ge-w3c/releases/download/GE-Proton11-7-W3C-2/GE-Proton11-7-W3C.tar.gz
(cd "$BASE/downloads" && sha256sum -c SHA256SUMS --ignore-missing)
tar -xzf "$BASE/downloads/GE-Proton11-7-W3C.tar.gz" -C "$BASE/runners"
mv "$BASE/runners/GE-Proton11-7-W3C" "$BASE/runners/GE-Proton11-7-W3C-2"
ln -sfn "$BASE/runners/GE-Proton11-7-W3C-2" \
  ~/.local/share/lutris/runners/wine/GE-Proton11-7-W3C-2
```

### B) Optional — Normal Warcraft III Soda Runner: `soda-11.0-10-wc3-certfix`

Only needed if you want normal Warcraft III in a separate Soda prefix (e.g., if `BlizzardBrowser.exe` gets stuck on the lion gates under Proton on your GPU/driver).

1. Download and extract `soda-11.0-10`:
   ```bash
   curl -L -o "$BASE/downloads/soda-11.0-10-x86_64.tar.xz" \
     https://github.com/bottlesdevs/wine/releases/download/soda-11.0-10/soda-11.0-10-x86_64.tar.xz
   tar -xf "$BASE/downloads/soda-11.0-10-x86_64.tar.xz" -C "$BASE/runners"
   mv "$BASE/runners/soda-11.0-10" "$BASE/runners/soda-11.0-10-wc3-certfix"
   ```
2. **Apply the verified 1-byte `crypt32.dll` fix (prevents "Please check your VPN"):**  
   Warcraft III passes an 88-byte `CERT_CHAIN_ENGINE_CONFIG` struct to `CertCreateCertificateChainEngine`; unpatched `soda-11.0-10` rejects 88 bytes with `E_INVALIDARG`.
   ```bash
   BASE="$BASE" python3 - <<'PY'
   import hashlib, os, pathlib, shutil
   dll = pathlib.Path(os.environ["BASE"]) / "runners/soda-11.0-10-wc3-certfix/lib/wine/x86_64-windows/crypt32.dll"
   h = hashlib.sha256(dll.read_bytes()).hexdigest()
   assert h == "543e5c5ae1f9ccd15c7792478337c924ac473ee8c5598445a5d8418c41973437", h
   shutil.copy2(dll, dll.with_suffix(".dll.before-certfix"))
   data = bytearray(dll.read_bytes())
   assert data[245101] == 0xEF
   data[245101] = 0xE7
   dll.write_bytes(data)
   assert hashlib.sha256(dll.read_bytes()).hexdigest() == "50d8026f4e9d868f0207917b3f84e73812b81822952ccbbac03c8f2290cf7523"
   print("crypt32.dll patched OK")
   PY
   ```
3. Symlink into Lutris:
   ```bash
   ln -sfn "$BASE/runners/soda-11.0-10-wc3-certfix" \
     ~/.local/share/lutris/runners/wine/soda-11.0-10-wc3-certfix
   ```

---

## 3. Shared Wine Registry (`user.reg`) Overrides

Add to your prefix(es) (`w3champions-ge/prefix/user.reg`, and `warcraft-soda/prefix/user.reg` if using dual-prefix):
```ini
[Software\\Wine\\AppDefaults\\BlizzardBrowser.exe]
"Version"="win10"

[Software\\Wine\\AppDefaults\\msedgewebview2.exe]
"Version"="win7"
```
- Keep the prefix's default Windows version at **`win10`** (setting it to `win11` causes a white screen in W3Champions).
- `msedgewebview2.exe = win7` is **required** so the Tauri WebView2 UI renders instead of a blank/white window.
- Disable `locationapi` (`overrides: {locationapi: d}`) in Lutris Wine settings.

---

## 4. Set Up the W3Champions Prefix (`GE-Proton11-7-W3C-2`)

1. **Initialize the GE-Proton prefix via `umu-run`** (creates `system.reg`, `wscript.exe`, and `drive_c/users/steamuser`):
   ```bash
   mkdir -p "$BASE/w3champions-ge/prefix"
   WINEPREFIX="$BASE/w3champions-ge/prefix" PROTONPATH="$BASE/runners/GE-Proton11-7-W3C-2" \
     PROTON_NO_NTSYNC=0 WINENTSYNC=1 WINE_SIMULATE_WRITECOPY=1 GAMEID=umu-default \
     umu-run wineboot -u
   ```
   *(Apply the Section 3 `user.reg` rules now.)*
2. **Unify `steamuser` and `$USER` inside `drive_c/users/`:**
   - Fresh Proton prefixes have `steamuser` as a real directory: create `$USER -> steamuser`.
   - Cloned Wine prefixes have `$USER` as a real directory: create `steamuser -> $USER`.
   ```bash
   ln -sfn steamuser "$BASE/w3champions-ge/prefix/drive_c/users/$USER"
   ```
3. *(Optional — only if reusing an existing `Warcraft III` folder or Soda prefix)* **Symlink the shared `Warcraft III` directory** to avoid duplicating ~33 GiB:
   ```bash
   mkdir -p "$BASE/w3champions-ge/prefix/drive_c/Program Files (x86)"
   ln -sfn "$BASE/warcraft-soda/prefix/drive_c/Program Files (x86)/Warcraft III" \
     "$BASE/w3champions-ge/prefix/drive_c/Program Files (x86)/Warcraft III"
   ```
   **Never run Soda and Proton on the same `prefix/` directory** — share only the `Warcraft III` game folder.
4. **Download & install Microsoft Edge WebView2 Runtime (REQUIRED), Battle.net, and W3Champions 1.6.x MSI:**
   ```bash
   curl -L -o "$BASE/downloads/MicrosoftEdgeWebView2RuntimeInstallerX64.exe" \
     "https://go.microsoft.com/fwlink/p/?LinkId=2124701"
   curl -L -o "$BASE/downloads/Battle.net-Setup.exe" \
     "https://downloader.battle.net/download/getInstallerForGame?os=win&gameProgram=BATTLENET_APP&version=Live"
   curl -L -o "$BASE/downloads/W3Champions_latest_x64_en-US.msi" \
     "https://update-service.w3champions.com/api/launcher-e"

   export UMU_ENV="WINEPREFIX=$BASE/w3champions-ge/prefix PROTONPATH=$BASE/runners/GE-Proton11-7-W3C-2 PROTON_NO_NTSYNC=0 WINENTSYNC=1 WINE_SIMULATE_WRITECOPY=1 GAMEID=umu-default"
   env $UMU_ENV umu-run "$BASE/downloads/MicrosoftEdgeWebView2RuntimeInstallerX64.exe"
   env $UMU_ENV umu-run "$BASE/downloads/Battle.net-Setup.exe"
   env $UMU_ENV umu-run msiexec /i "$BASE/downloads/W3Champions_latest_x64_en-US.msi"
   ```
5. **Sign into Battle.net inside the GE prefix and install or locate Warcraft III:**
   - Fresh install: install Warcraft III to `C:\Program Files (x86)\Warcraft III`.
   - Symlinked/existing install: click **"Locate the game"** under Warcraft III and choose `C:\Program Files (x86)\Warcraft III`. This registers `HKLM\Software\Wow6432Node\Microsoft\Windows\CurrentVersion\Uninstall\Warcraft III` and `product.db` so `tauri_plugin_flo` resolves the path cleanly without re-downloading ~33 GiB.
6. **Keep Battle.net open for W3Champions handoff (`Battle.net.config`):**  
   In `$BASE/w3champions-ge/prefix/drive_c/users/steamuser/AppData/Roaming/Battle.net/Battle.net.config`, ensure `"Client": { "GameLaunchWindowBehavior": "0" }`.
7. **Silent launcher (no `cmd.exe` console window):**  
   Copy [templates/w3champions-lutris.cmd](../templates/w3champions-lutris.cmd) and [templates/w3champions-launch.vbs](../templates/w3champions-launch.vbs) with **CRLF** line endings into `$BASE/w3champions-ge/prefix/drive_c/`.
8. **Lutris entries (`W3Champions (GE-W3C)` and `Battle.net (GE-W3C)`):**
   - Runner: `GE-Proton11-7-W3C-2`
   - For W3Champions: Executable `drive_c/windows/system32/wscript.exe`, Arguments `//B //Nologo "C:\w3champions-launch.vbs"`
   - For Battle.net helper: Executable `drive_c/Program Files (x86)/Battle.net/Battle.net.exe`
   - Env: `PROTON_NO_NTSYNC=0`, `WINENTSYNC=1`, `W3C_SHARED_QUERY=1`, `WINE_SIMULATE_WRITECOPY=1` (add `DXVK_CONFIG_FILE` and `__GLX_VENDOR_LIBRARY_NAME=mesa` **only** on hybrid Intel/AMD + NVIDIA laptops; do **not** set `__GLX_VENDOR_LIBRARY_NAME=mesa` on single-GPU NVIDIA desktops).
   - Leave `dxvk_version`, `vkd3d_version`, and `Desktop` unset/false on Proton entries.

---

## 5. Optional — Separate Soda Prefix for Normal Warcraft III

If normal Warcraft III hangs on the lion gates under Proton:
```bash
mkdir -p "$BASE/warcraft-soda/prefix"
WINEPREFIX="$BASE/warcraft-soda/prefix" WINEDLLOVERRIDES="mscoree,mshtml=" \
  "$BASE/runners/soda-11.0-10-wc3-certfix/bin/wine" wineboot -u
WINEPREFIX="$BASE/warcraft-soda/prefix" \
  "$BASE/runners/soda-11.0-10-wc3-certfix/bin/wine" "$BASE/downloads/Battle.net-Setup.exe"
```
Apply the Section 3 `user.reg` rules (`BlizzardBrowser.exe = win10`), register **`Battle.net (W3C Lutris)`** and **`Warcraft III (Lutris)`** (`--exec="launch W3"`) with `soda-11.0-10-wc3-certfix`, DXVK/VKD3D enabled, `overrides: {locationapi: d}`, `WINENTSYNC=1`, `WINE_SIMULATE_WRITECOPY=1`.

---

## 6. Hybrid GPU, Hyprland & Diagnostics

- Run `python3 wc3_lutris.py --doctor` anytime for a read-only check of runners, WebView2, `Battle.net.config`, FLO registry keys, and Lutris YAMLs.
- Hybrid GPU DXVK config template: [templates/dxvk-hybrid-gpu.conf.tmpl](../templates/dxvk-hybrid-gpu.conf.tmpl)
- Hyprland window rules (Lua & `.conf`): [templates/hyprland-rules.lua](../templates/hyprland-rules.lua), [templates/hyprland-rules.conf](../templates/hyprland-rules.conf)
