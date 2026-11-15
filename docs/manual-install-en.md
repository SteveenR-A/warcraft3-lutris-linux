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

Assume `BASE=~/Games/warcraft-lutris` (adjust to taste, e.g., `/mnt/Games/...`).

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
   python3 - <<'PY'
   import hashlib, pathlib, shutil
   dll = pathlib.Path.home() / "Games/warcraft-lutris/runners/soda-11.0-10-wc3-certfix/lib/wine/x86_64-windows/crypt32.dll"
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
3. Symlink the runner into Lutris:
   ```bash
   mkdir -p ~/.local/share/lutris/runners/wine
   ln -sfn "$BASE/runners/soda-11.0-10-wc3-certfix" \
     ~/.local/share/lutris/runners/wine/soda-11.0-10-wc3-certfix
   ```

### B) W3Champions `1.6.27+`: `GE-Proton11-7-W3C-2`

W3Champions `1.6.27+` launches Warcraft III through Battle.net and adopts the game process (`IsProcessInJob`). Unpatched Wine/Soda rejects this with `ERROR_ACCESS_DENIED` (`E3000`).

1. Download and verify SHA-256 from `davex32/proton-ge-w3c`:
   ```bash
   curl -L -o "$BASE/downloads/SHA256SUMS" \
     https://github.com/davex32/proton-ge-w3c/releases/download/GE-Proton11-7-W3C-2/SHA256SUMS
   curl -L -o "$BASE/downloads/GE-Proton11-7-W3C.tar.gz" \
     https://github.com/davex32/proton-ge-w3c/releases/download/GE-Proton11-7-W3C-2/GE-Proton11-7-W3C.tar.gz
   (cd "$BASE/downloads" && sha256sum -c SHA256SUMS --ignore-missing)
   tar -xzf "$BASE/downloads/GE-Proton11-7-W3C.tar.gz" -C "$BASE/runners"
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

## 4. Battle.net & Normal Warcraft III (Soda Prefix)

1. Register **`Battle.net (W3C Lutris)`** pointing to `$BASE/warcraft-soda/prefix` with `soda-11.0-10-wc3-certfix`, explicit DXVK and VKD3D-Proton paths, `esync=false`, `fsync=false`, `WINENTSYNC=1`, `WINE_SIMULATE_WRITECOPY=1`, `__GLX_VENDOR_LIBRARY_NAME=mesa`.
2. Sign into Battle.net and install Warcraft III into `C:\Program Files (x86)\Warcraft III`.
3. Register **`Warcraft III (Lutris)`** on the same prefix with `--exec="launch W3"`.
4. Verify normal Warcraft III reaches the main menu cleanly.

---

## 5. W3Champions Without Duplicating ~33 GiB

Never run Soda and Proton on the same `prefix/` directory. Instead, keep a compact `w3champions-ge/prefix` (`~4 GiB`) and symlink the game folder:

1. **Symlink the shared `Warcraft III` directory:**
   ```bash
   mkdir -p "$BASE/w3champions-ge/prefix/drive_c/Program Files (x86)"
   ln -sfn "$BASE/warcraft-soda/prefix/drive_c/Program Files (x86)/Warcraft III" \
     "$BASE/w3champions-ge/prefix/drive_c/Program Files (x86)/Warcraft III"
   ```
2. **Symlink `steamuser` to `$USER`** inside `w3champions-ge/prefix/drive_c/users/`.
3. **Install Battle.net and `W3Champions_Setup.exe`** into `$BASE/w3champions-ge/prefix` and sign into Battle.net inside that prefix.
4. **Update `Battle.net.config`** (`AppData/Roaming/Battle.net/Battle.net.config`): set `"Client": { "GameLaunchWindowBehavior": "0" }` so Battle.net remains open for W3Champions handoff.
5. **Silent launcher (no `cmd.exe` window):** copy [templates/w3champions-lutris.cmd](../templates/w3champions-lutris.cmd) and [templates/w3champions-launch.vbs](../templates/w3champions-launch.vbs) with CRLF line endings into `drive_c/`.
6. **Lutris entry `W3Champions (GE-W3C)`:**
   - Runner: `GE-Proton11-7-W3C-2`
   - Executable: `drive_c/windows/system32/wscript.exe`
   - Arguments: `//B //Nologo "C:\w3champions-launch.vbs"`
   - Env: `PROTON_NO_NTSYNC=0`, `WINENTSYNC=1`, `W3C_SHARED_QUERY=1`, `WINE_SIMULATE_WRITECOPY=1`, `__GLX_VENDOR_LIBRARY_NAME=mesa`, and `DXVK_CONFIG_FILE` if using hybrid GPU split.
   - Leave `dxvk_version`, `vkd3d_version`, and `Desktop` unset/false on Proton entries.

---

## 6. Hybrid GPU & Hyprland

- Hybrid GPU DXVK config template: [templates/dxvk-hybrid-gpu.conf.tmpl](../templates/dxvk-hybrid-gpu.conf.tmpl)
- Hyprland window rules (Lua & `.conf`): [templates/hyprland-rules.lua](../templates/hyprland-rules.lua), [templates/hyprland-rules.conf](../templates/hyprland-rules.conf)
