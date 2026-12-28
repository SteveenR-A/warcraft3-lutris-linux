# Guía de Instalación Manual (Español): Warcraft III + W3Champions en Lutris

Esta guía explica cómo instalar **Warcraft III Reforged** y **W3Champions `1.6.27+`** en Linux usando **Lutris**:
- **Opción A (Más simple — Prefijo único):** Solo `GE-Proton11-7-W3C-2` (`w3champions-ge/prefix`) para W3Champions + Battle.net (y también WC3 normal si el menú `BlizzardBrowser.exe` carga sin problemas en tu GPU/driver).
- **Opción B (Dual-prefix, 1 sola carpeta del juego):** `soda-11.0-10-wc3-certfix` para Warcraft III normal (evita el bloqueo en la puerta del león en portátiles híbridos / Wayland) + `GE-Proton11-7-W3C-2` para W3Champions, compartiendo **una única carpeta `Warcraft III` (~33 GiB)** mediante enlace simbólico.

---

## 1. Requisitos previos en Linux

1. **Lutris** (`lutris`) instalado junto con soporte Wine/DXVK/VKD3D-Proton.
2. **`umu-launcher`** (`umu-run`) instalado en el sistema (necesario para que Lutris ejecute `GE-Proton11-7-W3C-2`).
3. **Drivers Vulkan completos** (32 y 64 bits). En portátiles con GPU híbrida (Intel/AMD + NVIDIA), **deja visibles ambos ICD Vulkan** para poder repartir launchers en iGPU y juego en dGPU.
4. *(Recomendado)* Kernel 6.14+ con `/dev/ntsync` activo para mejor rendimiento de sincronización Wine/Proton.

> **Importante:** Cierra Lutris antes de copiar o modificar archivos en `~/.local/share/lutris/`.

---

## 2. Descarga y preparación de runners

Exporta una carpeta base para reutilizarla en todos los pasos (ajústala a tu ruta preferida, p. ej. `/mnt/Games/...`):
```bash
export BASE="${BASE:-$HOME/Games/warcraft-lutris}"
mkdir -p "$BASE/runners" "$BASE/downloads" ~/.local/share/lutris/runners/wine
```

### A) Para W3Champions `1.6.27+`: `GE-Proton11-7-W3C-2` (Obligatorio para W3Champions)

Compilado por [`davex32/proton-ge-w3c`](https://github.com/davex32/proton-ge-w3c). Incluye los parches para `IsProcessInJob` (`E3000`), `.mrdata` solo lectura (`E1019`), `W3C_SHARED_QUERY=1` (stutter de `VirtualQueryEx`), sockets UDP de FLO (`IPV6_V6ONLY`/`IP_ECN`) y stacks 64 bits top-down (evita ventana congelada).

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

### B) Opcional — Runner Soda para Warcraft III normal: `soda-11.0-10-wc3-certfix`

Solo necesario si quieres ejecutar Warcraft III normal en un prefijo Soda dedicado (por ejemplo, si `BlizzardBrowser.exe` se queda en la puerta del león bajo Proton).

1. Descarga y extrae `soda-11.0-10`:
   ```bash
   curl -L -o "$BASE/downloads/soda-11.0-10-x86_64.tar.xz" \
     https://github.com/bottlesdevs/wine/releases/download/soda-11.0-10/soda-11.0-10-x86_64.tar.xz
   tar -xf "$BASE/downloads/soda-11.0-10-x86_64.tar.xz" -C "$BASE/runners"
   mv "$BASE/runners/soda-11.0-10" "$BASE/runners/soda-11.0-10-wc3-certfix"
   ```
2. **Aplica el parche verificado de 1 byte en `crypt32.dll` (evita «Please check your VPN»):**  
   Warcraft III pasa una estructura `CERT_CHAIN_ENGINE_CONFIG` de 88 bytes a `CertCreateCertificateChainEngine`; `soda-11.0-10` sin parchear la rechaza con `E_INVALIDARG`.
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
3. Enlaza el runner en Lutris:
   ```bash
   ln -sfn "$BASE/runners/soda-11.0-10-wc3-certfix" \
     ~/.local/share/lutris/runners/wine/soda-11.0-10-wc3-certfix
   ```

---

## 3. Configuración común en el registro Wine (`user.reg`)

En tu(s) prefijo(s) (`w3champions-ge/prefix/user.reg`, y `warcraft-soda/prefix/user.reg` si usas dual-prefix):
```ini
[Software\\Wine\\AppDefaults\\BlizzardBrowser.exe]
"Version"="win10"

[Software\\Wine\\AppDefaults\\msedgewebview2.exe]
"Version"="win7"
```
- Mantén la versión por defecto de Windows del prefijo en **`win10`** (si se cambia a `win11`, W3Champions muestra una pantalla blanca).
- `msedgewebview2.exe = win7` es **obligatorio** para que la UI Tauri/WebView2 renderice correctamente.
- Además, en opciones de Wine de Lutris: `locationapi = d` (deshabilitada).

---

## 4. Configuración del prefijo W3Champions (`GE-Proton11-7-W3C-2`)

1. **Inicializa el prefijo GE con `umu-run`** (crea `system.reg`, `wscript.exe` y el perfil `steamuser`):
   ```bash
   mkdir -p "$BASE/w3champions-ge/prefix"
   WINEPREFIX="$BASE/w3champions-ge/prefix" PROTONPATH="$BASE/runners/GE-Proton11-7-W3C-2" \
     PROTON_NO_NTSYNC=0 WINENTSYNC=1 WINE_SIMULATE_WRITECOPY=1 GAMEID=umu-default \
     umu-run wineboot -u
   ```
   *(Añade ahora las reglas `user.reg` de la sección 3).*
2. **Unifica `steamuser` y `$USER` dentro de `drive_c/users/`:**
   - En prefijos Proton nuevos, `steamuser` es la carpeta real: crea `$USER -> steamuser`.
   - En prefijos Wine clonados donde `$USER` es la carpeta real: crea `steamuser -> $USER`.
   ```bash
   ln -sfn steamuser "$BASE/w3champions-ge/prefix/drive_c/users/$USER"
   ```
3. *(Opcional — solo si reutilizas una carpeta `Warcraft III` existente o prefijo Soda)* **Enlaza `Warcraft III` por symlink** sin duplicar ~33 GiB:
   ```bash
   mkdir -p "$BASE/w3champions-ge/prefix/drive_c/Program Files (x86)"
   ln -sfn "$BASE/warcraft-soda/prefix/drive_c/Program Files (x86)/Warcraft III" \
     "$BASE/w3champions-ge/prefix/drive_c/Program Files (x86)/Warcraft III"
   ```
   **Nunca mezcles Soda y Proton sobre el mismo directorio `prefix/`** — comparte únicamente la carpeta `Warcraft III`.
4. **Descarga e instala Microsoft Edge WebView2 Runtime (OBLIGATORIO), Battle.net y W3Champions 1.6.x MSI:**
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
5. **Inicia sesión en Battle.net dentro del prefijo GE e instala o localiza Warcraft III:**
   - Instalación limpia: instala Warcraft III en `C:\Program Files (x86)\Warcraft III`.
   - Instalación enlazada por symlink: pulsa **"Buscar el juego" ("Locate the game")** en Warcraft III y elige `C:\Program Files (x86)\Warcraft III`. Esto registra `HKLM\Software\Wow6432Node\Microsoft\Windows\CurrentVersion\Uninstall\Warcraft III` y `product.db` para que `tauri_plugin_flo` encuentre el juego sin re-descargar los ~33 GiB.
6. **Mantén Battle.net abierto para el handoff (`Battle.net.config`):**  
   En `$BASE/w3champions-ge/prefix/drive_c/users/steamuser/AppData/Roaming/Battle.net/Battle.net.config`, asegura `"Client": { "GameLaunchWindowBehavior": "0" }`.
7. **Lanzador silencioso sin consola `cmd.exe`:**  
   Copia [templates/w3champions-lutris.cmd](../templates/w3champions-lutris.cmd) y [templates/w3champions-launch.vbs](../templates/w3champions-launch.vbs) con saltos **CRLF** a `$BASE/w3champions-ge/prefix/drive_c/`.
8. **Entradas de Lutris (`W3Champions (GE-W3C)` y `Battle.net (GE-W3C)`):**
   - Runner: `GE-Proton11-7-W3C-2`
   - W3Champions: Ejecutable `drive_c/windows/system32/wscript.exe`, Argumentos `//B //Nologo "C:\w3champions-launch.vbs"`
   - Battle.net auxiliar: Ejecutable `drive_c/Program Files (x86)/Battle.net/Battle.net.exe`
   - Variables: `PROTON_NO_NTSYNC=0`, `WINENTSYNC=1`, `W3C_SHARED_QUERY=1`, `WINE_SIMULATE_WRITECOPY=1` (añade `DXVK_CONFIG_FILE` y `__GLX_VENDOR_LIBRARY_NAME=mesa` **solo** en portátiles con GPU híbrida Intel/AMD + NVIDIA; **no** pongas `__GLX_VENDOR_LIBRARY_NAME=mesa` en escritorios con solo NVIDIA).
   - **No** fijes `dxvk_version`, `vkd3d_version` ni `Desktop: true` en entradas Proton.

---

## 5. Opcional — Prefijo Soda separado para Warcraft III normal

Si el menú principal de Warcraft III normal se queda en la puerta del león bajo Proton:
```bash
mkdir -p "$BASE/warcraft-soda/prefix"
WINEPREFIX="$BASE/warcraft-soda/prefix" WINEDLLOVERRIDES="mscoree,mshtml=" \
  "$BASE/runners/soda-11.0-10-wc3-certfix/bin/wine" wineboot -u
WINEPREFIX="$BASE/warcraft-soda/prefix" \
  "$BASE/runners/soda-11.0-10-wc3-certfix/bin/wine" "$BASE/downloads/Battle.net-Setup.exe"
```
Añade `BlizzardBrowser.exe = win10` en `user.reg`, registra **`Battle.net (W3C Lutris)`** y **`Warcraft III (Lutris)`** (`--exec="launch W3"`) con `soda-11.0-10-wc3-certfix`, DXVK/VKD3D activados, `overrides: {locationapi: d}`, `WINENTSYNC=1`, `WINE_SIMULATE_WRITECOPY=1`.

---

## 6. GPU híbrida, Hyprland y Diagnóstico

- Ejecuta `python3 wc3_lutris.py --doctor` en cualquier momento para verificar en modo solo lectura los runners, WebView2, `Battle.net.config`, claves del registro FLO y YAMLs de Lutris.
- Plantilla DXVK GPU híbrida: [templates/dxvk-hybrid-gpu.conf.tmpl](../templates/dxvk-hybrid-gpu.conf.tmpl)
- Reglas Hyprland (Lua y `.conf`): [templates/hyprland-rules.lua](../templates/hyprland-rules.lua), [templates/hyprland-rules.conf](../templates/hyprland-rules.conf)
