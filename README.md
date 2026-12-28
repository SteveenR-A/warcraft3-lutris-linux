# Warcraft III & W3Champions on Linux (Lutris)

Bilingual (ES / EN) installer wizard, diagnostic tool (`--doctor`), manual guide, and AI-agent runbook for running **Warcraft III Reforged** and **W3Champions `1.6.27+`** cleanly on Linux via **Lutris** — using [`davex32/proton-ge-w3c`](https://github.com/davex32/proton-ge-w3c) (`GE-Proton11-7-W3C-2`), either in a **single GE-Proton prefix** or in a **dual-prefix setup without duplicating the ~33 GiB game installation**.

---

## Modos disponibles / Available Modes

| Modo / Mode | Cuándo elegirlo / When to choose it | Runner(s) | Prefijo(s) / Prefix(es) |
| :--- | :--- | :--- | :--- |
| **`w3c-only`** *(prefijo único / single prefix)* | Quieres jugar **W3Champions** (y probar WC3 normal con el mismo runner) en un único prefijo limpio, o enlazar un `Warcraft III` ya existente con `--existing-wc3-dir`. | `GE-Proton11-7-W3C-2` (`umu-run`) | `w3champions-ge/prefix` |
| **`both`** *(dual-prefix, 1 carpeta de juego)* | Quieres **W3Champions** + **Warcraft III normal** (Campaña / Menú Blizzard) y en tu GPU/driver el menú normal se atasca en la puerta del león bajo Proton (`BlizzardBrowser.exe`). Comparte los ~33 GiB por **symlink**. | `soda-11.0-10-wc3-certfix` + `GE-Proton11-7-W3C-2` | `warcraft-soda/prefix` + `w3champions-ge/prefix` |
| **`wc3-only`** | Solo Warcraft III normal (Battle.net), sin W3Champions. | `soda-11.0-10-wc3-certfix` (`wine`) | `warcraft-soda/prefix` |

### Detalles clave / Why this works cleanly

1. **W3Champions `1.6.27+` (`GE-Proton11-7-W3C-2` de [`davex32/proton-ge-w3c`](https://github.com/davex32/proton-ge-w3c)):**  
   Incluye los parches para `IsProcessInJob` (evita `E3000`), `.mrdata` read-only (evita `E1019`), `W3C_SHARED_QUERY=1` (elimina el stutter de `VirtualQueryEx`), `IPV6_V6ONLY`/`IP_ECN` para FLO y stacks de 64 bits top-down (evita ventana congelada).
2. **Microsoft Edge WebView2 Runtime + `msedgewebview2.exe=win7` + `win10`:**  
   W3Champions `1.6.x` (instalador oficial `.msi` en `https://update-service.w3champions.com/api/launcher-e`) usa **Tauri/WebView2**. El asistente descarga e indica cómo instalar `MicrosoftEdgeWebView2RuntimeInstallerX64.exe` y configura `msedgewebview2.exe=win7` en `user.reg` (mientras el prefijo permanece en `win10`, nunca `win11`, para evitar pantalla blanca).
3. **Soda (`soda-11.0-10-wc3-certfix`) opcional para el menú normal de WC3 (`both` / `wc3-only`):**  
   - En algunos equipos (especialmente portátiles con GPU híbrida / Wayland), `BlizzardBrowser.exe` bajo Proton falla 6 veces al lanzar el proceso GPU y se queda en la puerta del león; con Soda + parche de 1 byte en `crypt32.dll` (`88 bytes`, evita «Please check your VPN») + `BlizzardBrowser.exe=win10`, el menú normal carga limpio.
   - Al enlazar `drive_c/Program Files (x86)/Warcraft III` por symlink entre prefijos se ahorran ~33 GiB. **Nunca mezcles Wine/Soda y Proton/umu dentro del mismo directorio `prefix/`.**

---

## Inicio rápido (Asistente y Diagnóstico) / Quick Start (Wizard & Doctor)

Requisitos / Requirements: `python3` (3.10+), `lutris`, `tar`/`xz`, y `umu-launcher` (`umu-run`) para W3Champions.

```bash
git clone https://github.com/SteveenR-A/warcraft3-lutris-linux.git
cd warcraft3-lutris-linux

# Asistente interactivo (ES / EN)
./install.sh

# Diagnóstico de solo lectura (detecta WebView2, registro FLO, Battle.net.config, YAMLs, GPU)
python3 wc3_lutris.py --doctor

# Ejemplo CLI: prefijo único GE-Proton11-7-W3C-2 (con descarga de instaladores)
python3 wc3_lutris.py --non-interactive --mode w3c-only --download-installers --dry-run

# Ejemplo CLI: dual-prefix (Soda + GE-Proton) compartiendo 1 carpeta de juego
python3 wc3_lutris.py --non-interactive --mode both --download-installers --dry-run
```

Opciones principales / Main CLI flags:
- `--mode w3c-only | both | wc3-only`
- `--base-dir <path>` (default: `~/Games/warcraft-lutris`)
- `--existing-wc3-dir <path>` (reutiliza una carpeta `Warcraft III` existente por symlink sin re-descargar)
- `--download-installers` (descarga `Battle.net-Setup.exe`, `MicrosoftEdgeWebView2RuntimeInstallerX64.exe` y `W3Champions_latest_x64_en-US.msi`)
- `--run-installers` (lanza automáticamente los instaladores Windows pendientes en cada prefijo)
- `--hybrid-gpu auto | on | off` (en portátiles Intel/AMD + NVIDIA genera `dxvk-hybrid-gpu.conf` y aplica `__GLX_VENDOR_LIBRARY_NAME=mesa`; en escritorios NVIDIA dedicados los omite automáticamente)
- `--silent-vbs / --no-silent-vbs` (lanzador silencioso `wscript.exe` para ocultar `cmd.exe` al abrir W3Champions)
- `--doctor` (auditoría read-only de runners, prefijos, WebView2, registro FLO y YAMLs de Lutris)
- `--dry-run` (simula todos los pasos sin tocar archivos ni `pga.db`)

---

## Problemas comunes / Common Troubleshooting (`#linux-support`)

1. **`"Battle.net is not running"` en W3Champions:**  
   - Battle.net debe ejecutarse **en el mismo prefijo** que W3Champions y permanecer abierto al lanzar el juego (`"Client": { "GameLaunchWindowBehavior": "0" }` en `AppData/Roaming/Battle.net/Battle.net.config`).
   - El lanzador incluido (`w3champions-lutris.cmd` + `w3champions-launch.vbs`) inicia Battle.net automáticamente antes de W3Champions. Si Battle.net tarda en iniciar sesión la primera vez, pulsa **Retry** en W3Champions en cuanto Battle.net quede conectado.
2. **`ERROR tauri_plugin_flo::platform: Failed to resolve Warcraft III installation: unable to determine the Warcraft III installation path`:**  
   - Ocurre cuando W3Champions/FLO no encuentra la clave de registro `HKLM\Software\Wow6432Node\Microsoft\Windows\CurrentVersion\Uninstall\Warcraft III` (`InstallLocation`) o `product.db` dentro de ese prefijo (muy común al enlazar/reutilizar una carpeta `Warcraft III` o tras recrear el prefijo).
   - **Solución:** abre **`Battle.net (GE-W3C)`** en el mismo prefijo, ve a Warcraft III, pulsa **"Locate the game" / "Buscar el juego"** y selecciona `C:\Program Files (x86)\Warcraft III` (luego ejecuta `python3 wc3_lutris.py --doctor` para confirmar `WC3 Registry (FLO): OK`).
3. **Pantalla blanca / ventana vacía en W3Champions:**  
   - Instala `MicrosoftEdgeWebView2RuntimeInstallerX64.exe` en el prefijo GE, verifica `msedgewebview2.exe = win7` en `user.reg`, y asegúrate de que la versión por defecto de Windows del prefijo sea **`win10`** (no `win11`).
4. **`E3000`, `E1019`, ventana congelada o micro-stutters en partida:**  
   - Usa `GE-Proton11-7-W3C-2` con `W3C_SHARED_QUERY=1` y `WINE_SIMULATE_WRITECOPY=1` (no fijes `dxvk_version` ni `vkd3d_version` en entradas Proton de Lutris).

---

## Documentación / Documentation

- Guía manual paso a paso (Español): [docs/manual-install-es.md](docs/manual-install-es.md)
- Step-by-step manual guide (English): [docs/manual-install-en.md](docs/manual-install-en.md)
- Guía y contrato para agentes IA / AI Installer Runbook: [AGENTS.md](AGENTS.md) y [docs/ai-installer-guide.md](docs/ai-installer-guide.md)
- Plantillas / Templates:
  - Split GPU híbrida DXVK: [templates/dxvk-hybrid-gpu.conf.tmpl](templates/dxvk-hybrid-gpu.conf.tmpl)
  - Lanzadores Battle.net + W3Champions sin consola: [templates/w3champions-lutris.cmd](templates/w3champions-lutris.cmd), [templates/w3champions-launch.vbs](templates/w3champions-launch.vbs)
  - Reglas Hyprland (Lua y `.conf`): [templates/hyprland-rules.lua](templates/hyprland-rules.lua), [templates/hyprland-rules.conf](templates/hyprland-rules.conf)
- Prueba ABI `crypt32.dll` (88 bytes): [tools/cert-probe.c](tools/cert-probe.c)

## Tests

```bash
python3 -m unittest discover -s tests -v
```
