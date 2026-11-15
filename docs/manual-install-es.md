# Guía de Instalación Manual (Español): Warcraft III + W3Champions en Lutris

Esta guía explica cómo instalar **Warcraft III Reforged** en Linux usando **Lutris**:
- **Escenario 1:** Solo Warcraft III normal (Battle.net).
- **Escenario 2:** Warcraft III normal + W3Champions `1.6.27+` **compartiendo una sola carpeta del juego (~33 GiB)** mediante enlace simbólico.

---

## 1. Requisitos previos en Linux

1. **Lutris** (`lutris`) instalado junto con soporte Wine/DXVK/VKD3D-Proton.
2. **`umu-launcher`** (`umu-run`) instalado en el sistema (necesario para que Lutris ejecute `GE-Proton11-7-W3C-2`).
3. **Drivers Vulkan completos** (32 y 64 bits). En portátiles con GPU híbrida (Intel/AMD + NVIDIA), **deja visibles ambos ICD Vulkan** para poder repartir launchers en iGPU y juego en dGPU.

> **Importante:** Cierra Lutris antes de copiar o modificar archivos en `~/.local/share/lutris/`.

---

## 2. Descarga y preparación de runners

Supongamos una carpeta base (expórtala para usarla en todos los pasos; puedes cambiarla por `/mnt/Games/...`):
```bash
export BASE="${BASE:-$HOME/Games/warcraft-lutris}"
```

### A) Para Warcraft III normal: `soda-11.0-10-wc3-certfix`

1. Descarga `soda-11.0-10-x86_64.tar.xz` desde Bottles:
   ```bash
   mkdir -p "$BASE/runners" "$BASE/downloads"
   curl -L -o "$BASE/downloads/soda-11.0-10-x86_64.tar.xz" \
     https://github.com/bottlesdevs/wine/releases/download/soda-11.0-10/soda-11.0-10-x86_64.tar.xz
   tar -xf "$BASE/downloads/soda-11.0-10-x86_64.tar.xz" -C "$BASE/runners"
   mv "$BASE/runners/soda-11.0-10" "$BASE/runners/soda-11.0-10-wc3-certfix"
   ```
2. **Aplica el parche de 1 byte en `crypt32.dll` (evita «Please check your VPN»):**  
   Warcraft III usa una estructura `CERT_CHAIN_ENGINE_CONFIG` de 88 bytes en `CertCreateCertificateChainEngine`; `soda-11.0-10` sin parchear la rechaza con `E_INVALIDARG`.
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
   *(Aplica este parche antes de inicializar el prefijo; si ya existía un prefijo previo, verifica también que `drive_c/windows/system32/crypt32.dll` dentro del prefijo tenga ese mismo SHA-256).*
3. Enlaza el runner en Lutris:
   ```bash
   mkdir -p ~/.local/share/lutris/runners/wine
   ln -sfn "$BASE/runners/soda-11.0-10-wc3-certfix" \
     ~/.local/share/lutris/runners/wine/soda-11.0-10-wc3-certfix
   ```

### B) Para W3Champions `1.6.27+`: `GE-Proton11-7-W3C-2`

W3Champions `1.6.27+` lanza Warcraft III mediante Battle.net y adopta el proceso (`IsProcessInJob`). Wine/Soda sin este parche falla con `E3000`.

1. Descarga, verifica SHA-256 y renombra el directorio extraído (`GE-Proton11-7-W3C` -> `GE-Proton11-7-W3C-2`) desde `davex32/proton-ge-w3c`:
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

## 3. Configuración común en el registro Wine (`user.reg`)

En **ambos** prefijos (`warcraft-soda/prefix/user.reg` y `w3champions-ge/prefix/user.reg`):
```ini
[Software\\Wine\\AppDefaults\\BlizzardBrowser.exe]
"Version"="win10"

[Software\\Wine\\AppDefaults\\msedgewebview2.exe]
"Version"="win7"
```
- `BlizzardBrowser.exe = win10`: evita fallos del proceso GPU al dibujar la interfaz de Warcraft III bajo Soda.
- `msedgewebview2.exe = win7`: mejora la compatibilidad de WebView2 en los launchers.
- Además, en opciones de Wine de Lutris: `locationapi = d` (deshabilitada).

---

## 4. Inicialización de prefijos, Battle.net y Warcraft III (Modo normal)

1. **Inicializa el prefijo Soda y descarga los instaladores** (si partes desde cero):
   ```bash
   mkdir -p "$BASE/warcraft-soda/prefix"
   WINEPREFIX="$BASE/warcraft-soda/prefix" WINEDLLOVERRIDES="mscoree,mshtml=" \
     "$BASE/runners/soda-11.0-10-wc3-certfix/bin/wine" wineboot -u
   curl -L -o "$BASE/downloads/Battle.net-Setup.exe" \
     "https://downloader.battle.net/download/getInstallerForGame?os=win&gameProgram=BATTLENET_APP&version=Live"
   WINEPREFIX="$BASE/warcraft-soda/prefix" \
     "$BASE/runners/soda-11.0-10-wc3-certfix/bin/wine" "$BASE/downloads/Battle.net-Setup.exe"
   ```
   *(Tras inicializar el prefijo, añade las reglas `user.reg` de la sección 3).*
2. Crea en Lutris (o mediante `./install.sh`) la entrada **`Battle.net (W3C Lutris)`** apuntando a:
   - Runner: `soda-11.0-10-wc3-certfix`
   - Prefijo: `$BASE/warcraft-soda/prefix`
   - Ejecutable: `.../drive_c/Program Files (x86)/Battle.net/Battle.net.exe`
   - DXVK y VKD3D-Proton activados con rutas explícitas (o déjalos que Lutris los gestione); `esync=false`, `fsync=false`, `WINENTSYNC=1`, `WINE_SIMULATE_WRITECOPY=1`, `__GLX_VENDOR_LIBRARY_NAME=mesa`.
3. Inicia sesión en Battle.net e instala Warcraft III en `C:\Program Files (x86)\Warcraft III`.
4. Crea la segunda entrada **`Warcraft III (Lutris)`** con el mismo ejecutable y prefijo, agregando argumento:
   ```text
   --exec="launch W3"
   ```
5. Prueba abrir **`Warcraft III (Lutris)`** hasta ver el menú principal completo.

---

## 5. Configuración de W3Champions sin duplicar los ~33 GiB del juego

**Regla de oro:** nunca ejecutes Soda y Proton sobre el mismo `prefix/`. En su lugar, usa un segundo prefijo ligero (`~4 GiB`) exclusivamente para `GE-Proton11-7-W3C-2`, compartiendo por symlink la carpeta del juego:

1. **Inicializa el prefijo GE con `umu-run`** (crea `system.reg`, `wscript.exe` y el perfil `steamuser`):
   ```bash
   mkdir -p "$BASE/w3champions-ge/prefix"
   WINEPREFIX="$BASE/w3champions-ge/prefix" PROTONPATH="$BASE/runners/GE-Proton11-7-W3C-2" \
     PROTON_NO_NTSYNC=0 WINENTSYNC=1 GAMEID=umu-default umu-run wineboot -u
   ```
2. **Enlaza `Warcraft III` sin duplicar espacio:**
   ```bash
   mkdir -p "$BASE/warcraft-soda/prefix/drive_c/Program Files (x86)/Warcraft III"
   mkdir -p "$BASE/w3champions-ge/prefix/drive_c/Program Files (x86)"
   ln -sfn "$BASE/warcraft-soda/prefix/drive_c/Program Files (x86)/Warcraft III" \
     "$BASE/w3champions-ge/prefix/drive_c/Program Files (x86)/Warcraft III"
   ```
3. **Unifica `steamuser` y `$USER` dentro de `drive_c/users/`:**
   - Si inicializaste un prefijo Proton nuevo, `steamuser` ya es la carpeta real: crea `$USER -> steamuser`.
   - Si clonaste un prefijo Wine previo donde `$USER` es la carpeta real: crea `steamuser -> $USER`.
   ```bash
   ln -sfn steamuser "$BASE/w3champions-ge/prefix/drive_c/users/$USER"
   ```
4. **Instala Battle.net y `w3champions-Setup-1.5.6.exe` dentro de `$BASE/w3champions-ge/prefix`:**
   ```bash
   curl -L -o "$BASE/downloads/w3champions-Setup-1.5.6.exe" \
     https://github.com/w3champions/launcher/releases/download/v1.5.6/w3champions-Setup-1.5.6.exe
   WINEPREFIX="$BASE/w3champions-ge/prefix" PROTONPATH="$BASE/runners/GE-Proton11-7-W3C-2" \
     umu-run "$BASE/downloads/Battle.net-Setup.exe"
   WINEPREFIX="$BASE/w3champions-ge/prefix" PROTONPATH="$BASE/runners/GE-Proton11-7-W3C-2" \
     umu-run "$BASE/downloads/w3champions-Setup-1.5.6.exe"
   ```
   Inicia sesión en Battle.net dentro de este prefijo.
5. **Ajusta `Battle.net.config`** en `$BASE/w3champions-ge/prefix/drive_c/users/steamuser/AppData/Roaming/Battle.net/Battle.net.config` (o el perfil activo enlazado):
   - Asegúrate de tener `"GameLaunchWindowBehavior": "0"` dentro de `"Client"` (mantiene Battle.net abierto en segundo plano para que W3Champions reciba el handoff).
6. **Lanzador silencioso sin consola `cmd.exe`:**
   Copia [templates/w3champions-lutris.cmd](../templates/w3champions-lutris.cmd) y [templates/w3champions-launch.vbs](../templates/w3champions-launch.vbs) con saltos CRLF a `drive_c/` del prefijo GE.
7. **Opciones de Lutris para `W3Champions (GE-W3C)`:**
   - Runner: `GE-Proton11-7-W3C-2`
   - Ejecutable: `drive_c/windows/system32/wscript.exe`
   - Argumentos: `//B //Nologo "C:\w3champions-launch.vbs"`
   - Variables de entorno:
     - `PROTON_NO_NTSYNC=0`
     - `WINENTSYNC=1`
     - `W3C_SHARED_QUERY=1`
     - `WINE_SIMULATE_WRITECOPY=1`
     - `__GLX_VENDOR_LIBRARY_NAME=mesa`
     - `DXVK_CONFIG_FILE=$BASE/dxvk-hybrid-gpu.conf` *(si tienes GPU híbrida)*
   - **No** fijes `dxvk_version`, `vkd3d_version` ni `Desktop: true` en entradas Proton (Lutris/Proton los gestionan internamente).

---

## 6. GPU híbrida (Intel/AMD + NVIDIA)

Si tienes gráficos integrados + GPU dedicada, usa [templates/dxvk-hybrid-gpu.conf.tmpl](../templates/dxvk-hybrid-gpu.conf.tmpl) reemplazando `{igpu_filter}` (ej. `Intel`) y `{dgpu_filter}` (ej. `NVIDIA`), y apunta `DXVK_CONFIG_FILE` a ese archivo. No ocultes Vulkan drivers con variables globales tipo `NVIDIA_only`.

---

## 7. Wayland / Hyprland (opcional)

Para evitar ventanas maximizadas forzadas, pérdida de foco de teclado al cambiar de workspace o atenuación (`dim_inactive`) sobre el juego, añade las reglas de [templates/hyprland-rules.lua](../templates/hyprland-rules.lua) (config Lua) o [templates/hyprland-rules.conf](../templates/hyprland-rules.conf) (`hyprland.conf`). Ambas respetan el workspace actual donde te encuentres.
