# Manual Installation Guide (English): Warcraft III + W3Champions on Lutris

This guide documents how to run **Warcraft III Reforged** on Linux via **Lutris**:
- **Scenario 1:** Normal Warcraft III (Battle.net) only.
- **Scenario 2:** Normal Warcraft III + W3Champions `1.6.27+` **sharing a single ~33 GiB game directory** via symlink.

---

## 1. Prerequisites

1. **Lutris** (`lutris`) with Wine/DXVK/VKD3D-Proton support.
2. **`umu-launcher`** (`umu-run`) installed (required by Lutris to launch `GE-Proton11-7-W3C-2`).
3. **Complete 32-bit & 64-bit Vulkan drivers.** On hybrid GPU laptops (Intel/AMD + NVIDIA), keep **both Vulkan ICDs visible** so launchers stay on the iGPU while the game uses the dGPU.

> **Important:** Close Lutris completely before editing files inside `~/.local/share/lutris/`.

---

## 2. Download & Prepare Runners

Assume a base directory (export it so every command below reuses it; adjust to taste, e.g., `/mnt/Games/...`):
```bash
export BASE="${BASE:-$HOME/Games/warcraft-lutris}"
```

### A) Normal Warcraft III: `soda-11.0-10-wc3-certfix`

1. Download `soda-11.0-10-x86_64.tar.xz` from Bottles:
   ```bash
   mkdir -p "$BASE/runners" "$BASE/downloads"
   curl -L -o "$BASE/downloads/soda-11.0-10-x86_64.tar.xz" \
     https://github.com/bottlesdevs/wine/releases/download/soda-11.0-10/soda-11.0-10-x86_64.tar.xz
   tar -xf "$BASE/downloads/soda-11.0-10-x86_64.tar.xz" -C "$BASE/runners"
   mv "$BASE/runners/soda-11.0-10" "$BASE/runners/soda-11.0-10-wc3-certfix"
   ```
2. **Apply the 1-byte `crypt32.dll` fix (prevents "Please check your VPN"):**  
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
   *(Apply this before initializing the Soda prefix; if a prefix already existed, also verify that `drive_c/windows/system32/crypt32.dll` inside the prefix matches that SHA-256).*
3. Symlink the runner into Lutris:
   ```bash
   mkdir -p ~/.local/share/lutris/runners/wine
   ln -sfn "$BASE/runners/soda-11.0-10-wc3-certfix" \
     ~/.local/share/lutris/runners/wine/soda-11.0-10-wc3-certfix
   ```

### B) W3Champions `1.6.27+`: `GE-Proton11-7-W3C-2`

W3Champions `1.6.27+` launches Warcraft III through Battle.net and adopts the game process (`IsProcessInJob`). Unpatched Wine/Soda rejects this with `ERROR_ACCESS_DENIED` (`E3000`).

1. Download, verify SHA-256, and rename the extracted directory (`GE-Proton11-7-W3C` -> `GE-Proton11-7-W3C-2`) from `davex32/proton-ge-w3c`:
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

---

## 3. Shared Wine Registry (`user.reg`) Overrides

Add to **both** prefixes (`warcraft-soda/prefix/user.reg` and `w3champions-ge/prefix/user.reg`):
```ini
[Software\\Wine\\AppDefaults\\BlizzardBrowser.exe]
"Version"="win10"

[Software\\Wine\\AppDefaults\\msedgewebview2.exe]
"Version"="win7"
```
Also disable `locationapi` (`overrides: {locationapi: d}`) in Lutris Wine settings.

---

## 4. Initialize Prefixes, Battle.net & Normal Warcraft III (Soda Prefix)

1. **Initialize the Soda prefix and download Battle.net Setup** (when starting from scratch):
   ```bash
   mkdir -p "$BASE/warcraft-soda/prefix"
   WINEPREFIX="$BASE/warcraft-soda/prefix" WINEDLLOVERRIDES="mscoree,mshtml=" \
     "$BASE/runners/soda-11.0-10-wc3-certfix/bin/wine" wineboot -u
   curl -L -o "$BASE/downloads/Battle.net-Setup.exe" \
     "https://downloader.battle.net/download/getInstallerForGame?os=win&gameProgram=BATTLENET_APP&version=Live"
   WINEPREFIX="$BASE/warcraft-soda/prefix" \
     "$BASE/runners/soda-11.0-10-wc3-certfix/bin/wine" "$BASE/downloads/Battle.net-Setup.exe"
   ```
   *(After initializing the prefix, add the Section 3 `user.reg` rules.)*
2. Register **`Battle.net (W3C Lutris)`** pointing to `$BASE/warcraft-soda/prefix` with `soda-11.0-10-wc3-certfix`, DXVK/VKD3D-Proton enabled, `esync=false`, `fsync=false`, `WINENTSYNC=1`, `WINE_SIMULATE_WRITECOPY=1`, `__GLX_VENDOR_LIBRARY_NAME=mesa`.
3. Sign into Battle.net and install Warcraft III into `C:\Program Files (x86)\Warcraft III`.
4. Register **`Warcraft III (Lutris)`** on the same prefix with `--exec="launch W3"`.
5. Verify normal Warcraft III reaches the main menu cleanly.

---

## 5. W3Champions Without Duplicating ~33 GiB

Never run Soda and Proton on the same `prefix/` directory. Instead, keep a compact `w3champions-ge/prefix` (`~4 GiB`) and symlink the game folder:

1. **Initialize the GE-Proton prefix via `umu-run`** (creates `system.reg`, `wscript.exe`, and `drive_c/users/steamuser`):
   ```bash
   mkdir -p "$BASE/w3champions-ge/prefix"
   WINEPREFIX="$BASE/w3champions-ge/prefix" PROTONPATH="$BASE/runners/GE-Proton11-7-W3C-2" \
     PROTON_NO_NTSYNC=0 WINENTSYNC=1 GAMEID=umu-default umu-run wineboot -u
   ```
2. **Symlink the shared `Warcraft III` directory:**
   ```bash
   mkdir -p "$BASE/warcraft-soda/prefix/drive_c/Program Files (x86)/Warcraft III"
   mkdir -p "$BASE/w3champions-ge/prefix/drive_c/Program Files (x86)"
   ln -sfn "$BASE/warcraft-soda/prefix/drive_c/Program Files (x86)/Warcraft III" \
     "$BASE/w3champions-ge/prefix/drive_c/Program Files (x86)/Warcraft III"
   ```
3. **Unify `steamuser` and `$USER` inside `drive_c/users/`:**
   - Fresh Proton prefixes have `steamuser` as a real directory: create `$USER -> steamuser`.
   - Cloned Wine prefixes have `$USER` as a real directory: create `steamuser -> $USER`.
   ```bash
   ln -sfn steamuser "$BASE/w3champions-ge/prefix/drive_c/users/$USER"
   ```
4. **Install Battle.net and `w3champions-Setup-1.5.6.exe`** into `$BASE/w3champions-ge/prefix`:
   ```bash
   curl -L -o "$BASE/downloads/w3champions-Setup-1.5.6.exe" \
     https://github.com/w3champions/launcher/releases/download/v1.5.6/w3champions-Setup-1.5.6.exe
   WINEPREFIX="$BASE/w3champions-ge/prefix" PROTONPATH="$BASE/runners/GE-Proton11-7-W3C-2" \
     umu-run "$BASE/downloads/Battle.net-Setup.exe"
   WINEPREFIX="$BASE/w3champions-ge/prefix" PROTONPATH="$BASE/runners/GE-Proton11-7-W3C-2" \
     umu-run "$BASE/downloads/w3champions-Setup-1.5.6.exe"
   ```
   Sign into Battle.net inside that prefix.
5. **Update `Battle.net.config`** (`drive_c/users/steamuser/AppData/Roaming/Battle.net/Battle.net.config`, or whichever profile is the active linked directory): set `"Client": { "GameLaunchWindowBehavior": "0" }` so Battle.net remains open for W3Champions handoff.
6. **Silent launcher (no `cmd.exe` window):** copy [templates/w3champions-lutris.cmd](../templates/w3champions-lutris.cmd) and [templates/w3champions-launch.vbs](../templates/w3champions-launch.vbs) with CRLF line endings into `drive_c/`.
7. **Lutris entry `W3Champions (GE-W3C)`:**
   - Runner: `GE-Proton11-7-W3C-2`
   - Executable: `drive_c/windows/system32/wscript.exe`
   - Arguments: `//B //Nologo "C:\w3champions-launch.vbs"`
   - Env: `PROTON_NO_NTSYNC=0`, `WINENTSYNC=1`, `W3C_SHARED_QUERY=1`, `WINE_SIMULATE_WRITECOPY=1`, `__GLX_VENDOR_LIBRARY_NAME=mesa`, and `DXVK_CONFIG_FILE` if using hybrid GPU split.
   - Leave `dxvk_version`, `vkd3d_version`, and `Desktop` unset/false on Proton entries.

---

## 6. Hybrid GPU & Hyprland

- Hybrid GPU DXVK config template: [templates/dxvk-hybrid-gpu.conf.tmpl](../templates/dxvk-hybrid-gpu.conf.tmpl)
- Hyprland window rules (Lua & `.conf`): [templates/hyprland-rules.lua](../templates/hyprland-rules.lua), [templates/hyprland-rules.conf](../templates/hyprland-rules.conf)
