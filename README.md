# Warcraft III & W3Champions on Linux (Lutris)

Bilingual (ES / EN) toolkit, manual installation guide, and AI-agent runbook for running **Warcraft III Reforged** and **W3Champions** cleanly on Linux via **Lutris** — with **or without** W3Champions, and **without duplicating the ~33 GiB game installation**.

---

## Arquitectura verificada / Verified Architecture

| Modo / Mode | Qué ejecuta / Purpose | Runner | Prefijo / Prefix | Juego / Game files |
| :--- | :--- | :--- | :--- | :--- |
| **Warcraft III normal** | Battle.net + Menú principal / Campaña / Ladder Blizzard | `soda-11.0-10-wc3-certfix` (Wine + parche `crypt32.dll` 88 bytes) | `warcraft-soda/prefix` | Carpeta real única (`~33 GiB`) |
| **W3Champions** | W3Champions `1.6.27+` (auto-lanzamiento de WC3 en segundo plano via FLO) | `GE-Proton11-7-W3C-2` (`umu-run`, parche `IsProcessInJob`) | `w3champions-ge/prefix` | **Symlink** a la misma carpeta `Warcraft III` |

### Por qué se separan los prefijos compartiendo un solo juego / Why separate prefixes share one game directory

1. **W3Champions `1.6.27+` necesita `GE-Proton11-7-W3C-2` (`IsProcessInJob`):**  
   W3Champions adopta el proceso `Warcraft III.exe` lanzado por Battle.net (`battlenet_handoff`, `stage="adopt"`). Wine/Soda sin parchear rechaza `IsProcessInJob` con `ERROR_ACCESS_DENIED` (`E3000`).
2. **Warcraft III normal necesita `Soda` (`soda-11.0-10-wc3-certfix`) para el menú principal:**  
   - En `soda-11.0-10`, `crypt32.dll` (`CertCreateCertificateChainEngine`) requiere aceptar estructuras de **88 bytes** (1 byte: `0xef -> 0xe7` en offset `245101`) para no atascarse en «Please check your VPN».
   - Bajo `GE-Proton11-7-W3C-2`, el navegador embebido `BlizzardBrowser.exe` sufre 6 cierres de GPU (`Failed to launch GPU process`) al cargar la UI del menú principal (quedando en la puerta del león), mientras que con **Soda + `BlizzardBrowser.exe=win10`** el menú carga limpio.
   - W3Champions no depende de esa pantalla de menú de `BlizzardBrowser.exe` y entra directo a partida/FLO en `GE-Proton11-7-W3C-2`.
3. **Cero duplicación de disco (~33 GiB ahorrados):**  
   Al enlazar `drive_c/Program Files (x86)/Warcraft III` en `w3champions-ge/prefix` mediante symlink hacia `warcraft-soda/prefix`, ambos entornos usan exactamente los mismos archivos del juego. **Nunca ejecutes Soda y Proton sobre el mismo directorio `prefix/`.**

---

## Inicio rápido (Asistente en terminal) / Quick Start (Terminal Wizard)

Requisitos / Requirements: `python3` (3.10+), `lutris`, `tar`/`xz`, y `umu-launcher` (`umu-run`) si vas a usar W3Champions.

```bash
git clone https://github.com/SteveenR-A/warcraft3-lutris-linux.git
cd warcraft3-lutris-linux

# Asistente interactivo (ES / EN)
./install.sh

# Simulación sin escribir en disco / Dry run without touching disk
python3 wc3_lutris.py --non-interactive --mode both --dry-run
```

Opciones principales / Main CLI flags:
- `--mode both | wc3-only | w3c-only`
- `--base-dir <path>` (default: `~/Games/warcraft-lutris`)
- `--existing-wc3-dir <path>` (para reutilizar una instalación existente de `Warcraft III` sin re-descargar)
- `--hybrid-gpu auto | on | off` (detecta iGPU + NVIDIA/dGPU y genera `dxvk-hybrid-gpu.conf`)
- `--silent-vbs / --no-silent-vbs` (lanzador silencioso `wscript.exe` para ocultar consola `cmd.exe` al abrir W3Champions)
- `--dry-run` (muestra todos los cambios sin modificar archivos ni `pga.db`)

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
