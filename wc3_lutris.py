#!/usr/bin/env python3
"""Interactive and CLI installer & diagnostic tool for Warcraft III and W3Champions on Linux via Lutris."""

from __future__ import annotations

import argparse
import dataclasses
import getpass
import hashlib
import json
import os
import pathlib
import platform
import re
import shutil
import sqlite3
import subprocess
import sys
import tarfile
import time
import urllib.request
from typing import Iterable

REPO_ROOT = pathlib.Path(__file__).resolve().parent
TEMPLATES_DIR = REPO_ROOT / "templates"

SODA_RELEASE_TAG = "soda-11.0-10"
SODA_RUNNER_NAME = "soda-11.0-10-wc3-certfix"
SODA_TARBALL_NAME = "soda-11.0-10-x86_64.tar.xz"
SODA_TARBALL_URL = (
    f"https://github.com/bottlesdevs/wine/releases/download/{SODA_RELEASE_TAG}/{SODA_TARBALL_NAME}"
)

# Exact 1-byte CertCreateCertificateChainEngine 88-byte struct compatibility patch for soda-11.0-10.
CRYPT32_PATCH_OFFSET = 245101
CRYPT32_OLD_BYTE = 0xEF
CRYPT32_NEW_BYTE = 0xE7
CRYPT32_BEFORE_SHA256 = "543e5c5ae1f9ccd15c7792478337c924ac473ee8c5598445a5d8418c41973437"
CRYPT32_AFTER_SHA256 = "50d8026f4e9d868f0207917b3f84e73812b81822952ccbbac03c8f2290cf7523"

GE_W3C_RELEASE_TAG = "GE-Proton11-7-W3C-2"
GE_W3C_RUNNER_NAME = "GE-Proton11-7-W3C-2"
GE_W3C_TARBALL_NAME = "GE-Proton11-7-W3C.tar.gz"
GE_W3C_TARBALL_URL = (
    f"https://github.com/davex32/proton-ge-w3c/releases/download/{GE_W3C_RELEASE_TAG}/{GE_W3C_TARBALL_NAME}"
)
GE_W3C_SHA256SUMS_URL = (
    f"https://github.com/davex32/proton-ge-w3c/releases/download/{GE_W3C_RELEASE_TAG}/SHA256SUMS"
)
BATTLENET_SETUP_URL = (
    "https://downloader.battle.net/download/getInstallerForGame?os=win&gameProgram=BATTLENET_APP&version=Live"
)
WEBVIEW2_SETUP_URL = "https://go.microsoft.com/fwlink/p/?LinkId=2124701"
WEBVIEW2_SETUP_NAME = "MicrosoftEdgeWebView2RuntimeInstallerX64.exe"
W3C_SETUP_URL = "https://update-service.w3champions.com/api/launcher-e"
W3C_SETUP_NAME = "W3Champions_latest_x64_en-US.msi"

VENDOR_FILTER_MAP = {
    "0x8086": "Intel",
    "0x10de": "NVIDIA",
    "0x1002": "AMD",
}

MESSAGES = {
    "es": {
        "banner": "=== Instalador / Configurador de Warcraft III y W3Champions en Lutris ===",
        "choose_mode": (
            "Modo de instalación:\n"
            "  1) Warcraft III normal (Soda) + W3Champions (GE-Proton11-7-W3C-2), 1 sola carpeta de juego por symlink [recomendado si el menú normal falla en Proton]\n"
            "  2) Solo W3Champions / prefijo único GE-Proton11-7-W3C-2 (independiente o enlazado a un Warcraft III existente)\n"
            "  3) Solo Warcraft III normal (Soda con parche certfix, sin W3Champions)\n"
            "Elige [1]: "
        ),
        "ask_base_dir": "Carpeta base donde guardar prefijos, runners y config",
        "ask_existing_wc3": "Ruta a carpeta 'Warcraft III' existente (vacío si la vas a instalar dentro del prefijo)",
        "ask_hybrid": "¿Usar split de GPU híbrida DXVK (iGPU={igpu} para launchers, dGPU={dgpu} para el juego)? [S/n]: ",
        "ask_silent": "¿Usar lanzador silencioso con wscript.exe (.vbs) para evitar consola cmd.exe en W3Champions? [S/n]: ",
        "ask_download": "¿Descargar/verificar runners desde GitHub si no están presentes? [S/n]: ",
        "ask_download_installers": "¿Descargar también Battle.net-Setup.exe, WebView2 Runtime y W3Champions MSI (1.6.x)? [S/n]: ",
        "ask_run_installers": "¿Ejecutar automáticamente los instaladores pendientes (WebView2, Battle.net, W3Champions) ahora? [s/N]: ",
        "ask_lutris": "¿Registrar las entradas en Lutris (~/.local/share/lutris)? [S/n]: ",
        "dry_run_note": "[DRY-RUN] Simulación activa: no se modificará ningún archivo.",
        "lutris_running": "ERROR: Lutris está en ejecución. Ciérralo antes de modificar pga.db.",
        "done_header": "\n=== Configuración completada ===",
    },
    "en": {
        "banner": "=== Warcraft III & W3Champions Lutris Installer / Configurator ===",
        "choose_mode": (
            "Install mode:\n"
            "  1) Normal Warcraft III (Soda) + W3Champions (GE-Proton11-7-W3C-2), single shared game dir via symlink [recommended if normal WC3 menu hangs on Proton]\n"
            "  2) W3Champions / single GE-Proton11-7-W3C-2 prefix (standalone or symlinked to an existing Warcraft III dir)\n"
            "  3) Normal Warcraft III only (Soda with certfix patch, no W3Champions)\n"
            "Select [1]: "
        ),
        "ask_base_dir": "Base directory for prefixes, runners, and config",
        "ask_existing_wc3": "Path to existing 'Warcraft III' folder (leave empty if installing fresh inside prefix)",
        "ask_hybrid": "Enable DXVK hybrid GPU split (iGPU={igpu} for launchers, dGPU={dgpu} for game)? [Y/n]: ",
        "ask_silent": "Use silent wscript.exe (.vbs) launcher to hide cmd.exe console for W3Champions? [Y/n]: ",
        "ask_download": "Download/verify runners from GitHub if missing? [Y/n]: ",
        "ask_download_installers": "Also download Battle.net-Setup.exe, WebView2 Runtime, and W3Champions MSI (1.6.x)? [Y/n]: ",
        "ask_run_installers": "Automatically launch pending Windows installers (WebView2, Battle.net, W3Champions) now? [y/N]: ",
        "ask_lutris": "Register entries in Lutris (~/.local/share/lutris)? [Y/n]: ",
        "dry_run_note": "[DRY-RUN] Simulation mode: no files will be modified.",
        "lutris_running": "ERROR: Lutris is currently running. Close Lutris before updating pga.db.",
        "done_header": "\n=== Configuration complete ===",
    },
}


@dataclasses.dataclass
class InstallPlan:
    lang: str
    mode: str  # "both", "wc3-only", "w3c-only"
    base_dir: pathlib.Path
    lutris_dir: pathlib.Path
    existing_wc3_dir: pathlib.Path | None
    hybrid_gpu: bool
    igpu_filter: str
    dgpu_filter: str
    silent_vbs: bool
    download_runners: bool
    download_installers: bool
    init_prefixes: bool
    register_lutris: bool
    dxvk_path: str | None
    vkd3d_path: str | None
    dry_run: bool
    run_installers: bool = False


def msg(lang: str, key: str, **kwargs: object) -> str:
    template = MESSAGES[lang][key]
    return template.format(**kwargs)


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def detect_gpus(drm_root: pathlib.Path = pathlib.Path("/sys/class/drm")) -> tuple[bool, str, str]:
    """Detect Intel/AMD iGPU + discrete GPU from Linux DRM sysfs vendor IDs."""
    found: list[str] = []
    if drm_root.is_dir():
        for vendor_file in sorted(drm_root.glob("card*/device/vendor")):
            try:
                vendor_id = vendor_file.read_text(encoding="utf-8").strip().lower()
            except OSError:
                continue
            name = VENDOR_FILTER_MAP.get(vendor_id)
            if name and name not in found:
                found.append(name)

    igpu = next((v for v in found if v in ("Intel", "AMD")), "Intel")
    dgpu = next((v for v in found if v == "NVIDIA"), "")
    if not dgpu and len(found) > 1:
        dgpu = next((v for v in found if v != igpu), "")
    is_hybrid = bool(dgpu and igpu and dgpu != igpu)
    return is_hybrid, igpu, (dgpu or "NVIDIA")


def is_lutris_running() -> bool:
    proc = subprocess.run(["pgrep", "-x", "lutris"], capture_output=True, text=True)
    if proc.returncode == 0:
        return True
    proc2 = subprocess.run(["pgrep", "-f", "/usr/bin/lutris"], capture_output=True, text=True)
    return proc2.returncode == 0


def find_latest_lutris_component(lutris_dir: pathlib.Path, subdir: str) -> str | None:
    runtime_dir = lutris_dir / "runtime" / subdir
    if not runtime_dir.is_dir():
        return None
    dirs = sorted([p for p in runtime_dir.iterdir() if p.is_dir()], key=lambda p: p.name)
    return str(dirs[-1]) if dirs else None


def prompt_yes_no(prompt_text: str, default: bool = True) -> bool:
    ans = input(prompt_text).strip().lower()
    if not ans:
        return default
    return ans in ("y", "yes", "s", "si", "sí")


def prompt_interactive(args: argparse.Namespace) -> InstallPlan:
    lang = args.lang
    if not lang:
        choice = input("Language / Idioma [1=Español, 2=English] (1): ").strip()
        lang = "en" if choice == "2" else "es"

    print(msg(lang, "banner"))
    mode_choice = input(msg(lang, "choose_mode")).strip()
    mode = {"1": "both", "2": "w3c-only", "3": "wc3-only", "": "both"}.get(mode_choice, "both")

    default_base = pathlib.Path(args.base_dir or (pathlib.Path.home() / "Games" / "warcraft-lutris"))
    base_raw = input(f"{msg(lang, 'ask_base_dir')} [{default_base}]: ").strip()
    base_dir = pathlib.Path(base_raw).expanduser() if base_raw else default_base

    existing_raw = input(f"{msg(lang, 'ask_existing_wc3')}: ").strip()
    existing_wc3_dir = pathlib.Path(existing_raw).expanduser() if existing_raw else None

    is_hybrid_detected, igpu, dgpu = detect_gpus()
    if args.hybrid_gpu == "auto":
        hybrid_gpu = prompt_yes_no(msg(lang, "ask_hybrid", igpu=igpu, dgpu=dgpu), default=is_hybrid_detected)
    else:
        hybrid_gpu = args.hybrid_gpu == "on"

    silent_vbs = True
    if mode in ("both", "w3c-only"):
        silent_vbs = prompt_yes_no(msg(lang, "ask_silent"), default=True)

    download_runners = prompt_yes_no(msg(lang, "ask_download"), default=True)
    download_installers = prompt_yes_no(msg(lang, "ask_download_installers"), default=True)
    run_installers = False
    if download_installers:
        run_installers = prompt_yes_no(msg(lang, "ask_run_installers"), default=False)
    register_lutris = prompt_yes_no(msg(lang, "ask_lutris"), default=True)

    lutris_dir = pathlib.Path(args.lutris_dir).expanduser()
    dxvk_path = args.dxvk_dir or find_latest_lutris_component(lutris_dir, "dxvk")
    vkd3d_path = args.vkd3d_dir or find_latest_lutris_component(lutris_dir, "vkd3d")

    return InstallPlan(
        lang=lang,
        mode=mode,
        base_dir=base_dir,
        lutris_dir=lutris_dir,
        existing_wc3_dir=existing_wc3_dir,
        hybrid_gpu=hybrid_gpu,
        igpu_filter=args.igpu_filter or igpu,
        dgpu_filter=args.dgpu_filter or dgpu,
        silent_vbs=silent_vbs,
        download_runners=download_runners,
        download_installers=download_installers,
        init_prefixes=args.init_prefixes,
        register_lutris=register_lutris,
        dxvk_path=dxvk_path,
        vkd3d_path=vkd3d_path,
        dry_run=args.dry_run,
        run_installers=run_installers,
    )


def plan_from_args(args: argparse.Namespace) -> InstallPlan:
    lang = args.lang or "es"
    lutris_dir = pathlib.Path(args.lutris_dir).expanduser()
    is_hybrid_detected, igpu, dgpu = detect_gpus()
    hybrid_gpu = is_hybrid_detected if args.hybrid_gpu == "auto" else (args.hybrid_gpu == "on")

    return InstallPlan(
        lang=lang,
        mode=args.mode,
        base_dir=pathlib.Path(args.base_dir or (pathlib.Path.home() / "Games" / "warcraft-lutris")).expanduser(),
        lutris_dir=lutris_dir,
        existing_wc3_dir=pathlib.Path(args.existing_wc3_dir).expanduser() if args.existing_wc3_dir else None,
        hybrid_gpu=hybrid_gpu,
        igpu_filter=args.igpu_filter or igpu,
        dgpu_filter=args.dgpu_filter or dgpu,
        silent_vbs=args.silent_vbs,
        download_runners=args.download,
        download_installers=args.download_installers,
        init_prefixes=args.init_prefixes,
        register_lutris=args.register_lutris,
        dxvk_path=args.dxvk_dir or find_latest_lutris_component(lutris_dir, "dxvk"),
        vkd3d_path=args.vkd3d_dir or find_latest_lutris_component(lutris_dir, "vkd3d"),
        dry_run=args.dry_run,
        run_installers=args.run_installers,
    )


def parse_sha256sums(text: str) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for line in text.splitlines():
        parts = line.strip().split()
        if len(parts) >= 2:
            digest = parts[0].lower()
            filename = parts[-1].lstrip("*")
            mapping[filename] = digest
    return mapping


def download_file(url: str, dest: pathlib.Path, dry_run: bool = False) -> None:
    if dry_run:
        print(f"[DRY-RUN] download {url} -> {dest}")
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": "warcraft3-lutris-linux/1.1"})
    try:
        with urllib.request.urlopen(req, timeout=120) as resp, tmp.open("wb") as out:
            total_header = resp.headers.get("Content-Length")
            total = int(total_header) if total_header and total_header.isdigit() else 0
            downloaded = 0
            last_pct = -10
            last_mb = 0
            print(f"Downloading {dest.name}...")
            while True:
                chunk = resp.read(256 * 1024)
                if not chunk:
                    break
                out.write(chunk)
                downloaded += len(chunk)
                if total > 0:
                    pct = int(downloaded * 100 / total)
                    if pct >= last_pct + 10:
                        last_pct = (pct // 10) * 10
                        print(
                            f"  {dest.name}: {pct}% ({downloaded / (1024 * 1024):.1f} / {total / (1024 * 1024):.1f} MiB)",
                            flush=True,
                        )
                else:
                    mb = downloaded // (20 * 1024 * 1024)
                    if mb > last_mb:
                        last_mb = mb
                        print(f"  {dest.name}: {downloaded / (1024 * 1024):.1f} MiB", flush=True)
        tmp.replace(dest)
        print(f"Saved {dest} ({downloaded / (1024 * 1024):.1f} MiB)")
    except Exception:
        if tmp.exists():
            tmp.unlink()
        raise


def safe_extract_tar(archive: pathlib.Path, dest_dir: pathlib.Path, dry_run: bool = False) -> pathlib.Path:
    """Safely extract tar archive and return top-level extracted directory."""
    if dry_run:
        print(f"[DRY-RUN] extract {archive} -> {dest_dir}")
        return dest_dir / archive.stem.split(".")[0]
    dest_dir.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive, "r:*") as tf:
        top_names: set[str] = set()
        for m in tf.getmembers():
            cleaned = m.name.lstrip("./")
            if cleaned:
                top_names.add(cleaned.split("/")[0])
        tf.extractall(dest_dir, filter="data")
    if len(top_names) == 1:
        return dest_dir / next(iter(top_names))
    return dest_dir


def apply_crypt32_certfix(dll_path: pathlib.Path, dry_run: bool = False) -> str:
    """Apply the verified 1-byte CertCreateCertificateChainEngine size check fix to soda-11.0-10 crypt32.dll."""
    if not dll_path.exists():
        return "missing"
    digest = sha256_file(dll_path)
    if digest == CRYPT32_AFTER_SHA256:
        return "already_patched"
    if digest != CRYPT32_BEFORE_SHA256:
        return f"skipped_unexpected_sha256:{digest}"

    data = bytearray(dll_path.read_bytes())
    if len(data) <= CRYPT32_PATCH_OFFSET or data[CRYPT32_PATCH_OFFSET] != CRYPT32_OLD_BYTE:
        return "skipped_unexpected_byte"

    if dry_run:
        print(f"[DRY-RUN] patch 1 byte at offset {CRYPT32_PATCH_OFFSET} in {dll_path}")
        return "dry_run_would_patch"

    backup = dll_path.with_suffix(".dll.before-certfix")
    if not backup.exists():
        shutil.copy2(dll_path, backup)
    data[CRYPT32_PATCH_OFFSET] = CRYPT32_NEW_BYTE
    dll_path.write_bytes(data)
    new_digest = sha256_file(dll_path)
    if new_digest != CRYPT32_AFTER_SHA256:
        raise RuntimeError(f"Post-patch SHA-256 mismatch on {dll_path}: {new_digest}")
    return "patched"


def ensure_user_reg_overrides(user_reg_path: pathlib.Path, dry_run: bool = False) -> None:
    """Ensure BlizzardBrowser.exe=win10 and msedgewebview2.exe=win7 exist in Wine user.reg."""
    desired_sections = {
        "[Software\\\\Wine\\\\AppDefaults\\\\BlizzardBrowser.exe]": '"Version"="win10"',
        "[Software\\\\Wine\\\\AppDefaults\\\\msedgewebview2.exe]": '"Version"="win7"',
    }
    existing = (
        user_reg_path.read_text(encoding="utf-8", errors="replace")
        if user_reg_path.exists()
        else "WINE REGISTRY Version 2\n"
    )
    lines = existing.splitlines()

    updated = False
    for section_prefix, version_line in desired_sections.items():
        idx = next((i for i, ln in enumerate(lines) if ln.startswith(section_prefix)), None)
        if idx is None:
            lines.extend(["", f"{section_prefix} 1", version_line])
            updated = True
            continue
        end = idx + 1
        while end < len(lines) and not lines[end].startswith("["):
            end += 1
        ver_idx = next((j for j in range(idx + 1, end) if lines[j].startswith('"Version"=')), None)
        if ver_idx is None:
            lines.insert(idx + 1, version_line)
            updated = True
        elif lines[ver_idx] != version_line:
            lines[ver_idx] = version_line
            updated = True

    if updated:
        if dry_run:
            print(f"[DRY-RUN] update Wine AppDefaults in {user_reg_path}")
            return
        user_reg_path.parent.mkdir(parents=True, exist_ok=True)
        if user_reg_path.exists():
            shutil.copy2(user_reg_path, user_reg_path.with_suffix(".reg.bak"))
        user_reg_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def update_battlenet_config(config_path: pathlib.Path, dry_run: bool = False) -> None:
    """Set Battle.net GameLaunchWindowBehavior to '0' (keep Battle.net open) for W3Champions handoff."""
    data: dict = {}
    if config_path.exists():
        data = json.loads(config_path.read_text(encoding="utf-8"))
    client = data.setdefault("Client", {})
    changed = False
    if client.get("GameLaunchWindowBehavior") != "0":
        client["GameLaunchWindowBehavior"] = "0"
        changed = True
    if not changed and config_path.exists():
        return
    if dry_run:
        print(f"[DRY-RUN] set Client.GameLaunchWindowBehavior='0' in {config_path}")
        return
    config_path.parent.mkdir(parents=True, exist_ok=True)
    if config_path.exists():
        shutil.copy2(config_path, config_path.with_suffix(".config.bak"))
    config_path.write_text(json.dumps(data, indent=4) + "\n", encoding="utf-8")


def link_shared_game_dir(target_wc3_dir: pathlib.Path, link_path: pathlib.Path, dry_run: bool = False) -> None:
    """Create symlink link_path -> target_wc3_dir so prefixes share a single Warcraft III directory."""
    if link_path.is_symlink():
        if os.readlink(link_path) == str(target_wc3_dir):
            return
        if dry_run:
            print(f"[DRY-RUN] update symlink {link_path} -> {target_wc3_dir}")
            return
        link_path.unlink()
    elif link_path.exists():
        if any(link_path.iterdir()):
            raise RuntimeError(
                f"Refusing to replace non-empty directory {link_path}; move or remove it manually first."
            )
        if dry_run:
            print(f"[DRY-RUN] replace empty dir {link_path} with symlink -> {target_wc3_dir}")
            return
        link_path.rmdir()

    if dry_run:
        print(f"[DRY-RUN] symlink {link_path} -> {target_wc3_dir}")
        return
    link_path.parent.mkdir(parents=True, exist_ok=True)
    link_path.symlink_to(target_wc3_dir)


def resolve_ge_user_profile(prefix_dir: pathlib.Path, username: str, dry_run: bool = False) -> pathlib.Path:
    """Resolve active Wine user profile inside Proton prefix and link steamuser <-> username cleanly."""
    users_dir = prefix_dir / "drive_c" / "users"
    steamuser = users_dir / "steamuser"
    user_dir = users_dir / username

    if user_dir.exists() and not user_dir.is_symlink():
        if not steamuser.exists() and not steamuser.is_symlink():
            if dry_run:
                print(f"[DRY-RUN] symlink {steamuser} -> {username}")
            else:
                steamuser.symlink_to(username)
        return user_dir

    if steamuser.exists() and not steamuser.is_symlink():
        if not user_dir.exists() and not user_dir.is_symlink():
            if dry_run:
                print(f"[DRY-RUN] symlink {user_dir} -> steamuser")
            else:
                user_dir.symlink_to("steamuser")
        return steamuser

    # Uninitialized prefix fallback: Proton defaults to steamuser on first boot.
    return steamuser


def umu_env_for_prefix(prefix_dir: pathlib.Path, runner_dir: pathlib.Path) -> dict[str, str]:
    env = os.environ.copy()
    env["WINEPREFIX"] = str(prefix_dir)
    env["PROTONPATH"] = str(runner_dir)
    env["PROTON_NO_NTSYNC"] = "0"
    env["WINENTSYNC"] = "1"
    env["WINE_SIMULATE_WRITECOPY"] = "1"
    env["GAMEID"] = "umu-default"
    return env


def init_wine_prefix(prefix_dir: pathlib.Path, runner_dir: pathlib.Path, is_proton: bool, dry_run: bool = False) -> None:
    """Initialize a fresh Wine or Proton prefix with wineboot -u if system.reg is missing."""
    if (prefix_dir / "system.reg").exists():
        return
    if dry_run:
        kind = "umu-run wineboot -u" if is_proton else "wineboot -u"
        print(f"[DRY-RUN] initialize prefix {prefix_dir} via {kind}")
        return

    prefix_dir.mkdir(parents=True, exist_ok=True)
    if is_proton:
        if not shutil.which("umu-run"):
            raise RuntimeError("umu-run is required to initialize the GE-Proton prefix (install umu-launcher).")
        env = umu_env_for_prefix(prefix_dir, runner_dir)
        subprocess.run(["umu-run", "wineboot", "-u"], env=env, check=True)
    else:
        env = os.environ.copy()
        env["WINEPREFIX"] = str(prefix_dir)
        env["WINEDLLOVERRIDES"] = "mscoree,mshtml="
        wine_bin = runner_dir / "bin" / "wine"
        wineserver_bin = runner_dir / "bin" / "wineserver"
        subprocess.run([str(wine_bin), "wineboot", "-u"], env=env, check=True)
        if wineserver_bin.exists():
            subprocess.run([str(wineserver_bin), "-w"], env=env, check=False)


def deploy_w3c_launchers(prefix_dir: pathlib.Path, dry_run: bool = False) -> None:
    """Write CRLF-terminated w3champions-lutris.cmd and w3champions-launch.vbs into drive_c."""
    drive_c = prefix_dir / "drive_c"
    for name in ("w3champions-lutris.cmd", "w3champions-launch.vbs"):
        src = TEMPLATES_DIR / name
        dst = drive_c / name
        content = src.read_text(encoding="utf-8").replace("\r\n", "\n")
        if dry_run:
            print(f"[DRY-RUN] write {dst}")
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        with dst.open("w", encoding="ascii", newline="\r\n") as f:
            f.write(content)


def write_dxvk_hybrid_conf(dest: pathlib.Path, igpu: str, dgpu: str, dry_run: bool = False) -> None:
    tmpl = (TEMPLATES_DIR / "dxvk-hybrid-gpu.conf.tmpl").read_text(encoding="utf-8")
    rendered = tmpl.format(igpu_filter=igpu, dgpu_filter=dgpu)
    if dry_run:
        print(f"[DRY-RUN] write {dest}")
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(rendered, encoding="utf-8")


def _yaml_scalar(val: object) -> str:
    if isinstance(val, bool):
        return "true" if val else "false"
    if isinstance(val, (int, float)):
        return str(val)
    s = str(val)
    if s == "" or re.search(r"[:#{}\[\],&*!|>'\"%@` ]", s) or s in ("true", "false", "null", "0", "1"):
        return "'" + s.replace("'", "''") + "'"
    return s


def dump_simple_yaml(data: dict, indent: int = 0) -> str:
    lines: list[str] = []
    prefix = " " * indent
    for key, val in data.items():
        if isinstance(val, dict):
            lines.append(f"{prefix}{key}:")
            lines.append(dump_simple_yaml(val, indent + 2))
        else:
            lines.append(f"{prefix}{key}: {_yaml_scalar(val)}")
    return "\n".join(lines)


def build_lutris_entries(
    plan: InstallPlan,
    soda_prefix: pathlib.Path,
    ge_prefix: pathlib.Path,
    dxvk_conf: pathlib.Path | None,
) -> list[dict]:
    entries: list[dict] = []

    def common_env(is_proton: bool, is_w3c: bool) -> dict[str, str]:
        env = {
            "WINENTSYNC": "1",
            "WINE_SIMULATE_WRITECOPY": "1",
        }
        if is_proton:
            env["PROTON_NO_NTSYNC"] = "0"
        if is_w3c:
            env["W3C_SHARED_QUERY"] = "1"
        if dxvk_conf is not None:
            env["DXVK_CONFIG_FILE"] = str(dxvk_conf)
            # Only steer GLX onto Mesa when routing launchers onto an Intel/AMD iGPU in hybrid mode.
            if plan.igpu_filter in ("Intel", "AMD"):
                env["__GLX_VENDOR_LIBRARY_NAME"] = "mesa"
        return env

    if plan.mode in ("both", "wc3-only"):
        wine_cfg: dict[str, object] = {
            "Desktop": False,
            "dxvk": True,
            "dxvk_nvapi": False,
            "esync": False,
            "fsync": False,
            "overrides": {"locationapi": "d"},
            "version": SODA_RUNNER_NAME,
            "vkd3d": True,
        }
        if plan.dxvk_path:
            wine_cfg["dxvk_version"] = plan.dxvk_path
        if plan.vkd3d_path:
            wine_cfg["vkd3d_version"] = plan.vkd3d_path

        entries.append(
            {
                "name": "Warcraft III (Lutris)",
                "slug": "warcraft-iii-lutris",
                "directory": str(soda_prefix),
                "executable": "Program Files (x86)/Battle.net/Battle.net.exe",
                "yaml": {
                    "game": {
                        "arch": "win64",
                        "args": '--exec="launch W3"',
                        "exe": str(soda_prefix / "drive_c/Program Files (x86)/Battle.net/Battle.net.exe"),
                        "prefix": str(soda_prefix),
                        "working_dir": str(soda_prefix / "drive_c/Program Files (x86)/Battle.net"),
                    },
                    "system": {
                        "disable_runtime": True,
                        "env": common_env(is_proton=False, is_w3c=False),
                        "gamemode": False,
                        "gpu": "",
                    },
                    "wine": wine_cfg,
                },
            }
        )
        entries.append(
            {
                "name": "Battle.net (W3C Lutris)",
                "slug": "battlenet-w3c-lutris",
                "directory": str(soda_prefix),
                "executable": "Program Files (x86)/Battle.net/Battle.net.exe",
                "yaml": {
                    "game": {
                        "arch": "win64",
                        "args": "",
                        "exe": str(soda_prefix / "drive_c/Program Files (x86)/Battle.net/Battle.net.exe"),
                        "prefix": str(soda_prefix),
                        "working_dir": str(soda_prefix / "drive_c/Program Files (x86)/Battle.net"),
                    },
                    "system": {
                        "disable_runtime": True,
                        "env": common_env(is_proton=False, is_w3c=False),
                        "gamemode": False,
                        "gpu": "",
                    },
                    "wine": dict(wine_cfg),
                },
            }
        )

    if plan.mode in ("both", "w3c-only"):
        if plan.silent_vbs:
            exe_rel = "windows/system32/wscript.exe"
            exe_args = '//B //Nologo "C:\\w3champions-launch.vbs"'
        else:
            exe_rel = "windows/system32/cmd.exe"
            exe_args = '/c "C:\\w3champions-lutris.cmd"'

        ge_wine_cfg: dict[str, object] = {
            "Desktop": False,
            "dxvk": True,
            "dxvk_nvapi": False,
            "esync": False,
            "fsync": False,
            "overrides": {"locationapi": "d"},
            "show_debug": "-all",
            "version": GE_W3C_RUNNER_NAME,
            "vkd3d": True,
        }

        entries.append(
            {
                "name": "W3Champions (GE-W3C)",
                "slug": "w3champions-ge-lutris",
                "directory": str(ge_prefix),
                "executable": exe_rel,
                "yaml": {
                    "game": {
                        "arch": "win64",
                        "args": exe_args,
                        "exe": str(ge_prefix / "drive_c" / exe_rel),
                        "prefix": str(ge_prefix),
                        "working_dir": str(ge_prefix / "drive_c/Program Files/W3Champions"),
                    },
                    "system": {
                        "disable_runtime": True,
                        "env": common_env(is_proton=True, is_w3c=True),
                        "gamemode": False,
                        "gpu": "",
                    },
                    "wine": dict(ge_wine_cfg),
                },
            }
        )
        entries.append(
            {
                "name": "Battle.net (GE-W3C)",
                "slug": "battlenet-ge-w3c-lutris",
                "directory": str(ge_prefix),
                "executable": "Program Files (x86)/Battle.net/Battle.net.exe",
                "yaml": {
                    "game": {
                        "arch": "win64",
                        "args": "",
                        "exe": str(ge_prefix / "drive_c/Program Files (x86)/Battle.net/Battle.net.exe"),
                        "prefix": str(ge_prefix),
                        "working_dir": str(ge_prefix / "drive_c/Program Files (x86)/Battle.net"),
                    },
                    "system": {
                        "disable_runtime": True,
                        "env": common_env(is_proton=True, is_w3c=True),
                        "gamemode": False,
                        "gpu": "",
                    },
                    "wine": dict(ge_wine_cfg),
                },
            }
        )

    return entries


def register_lutris_entries(plan: InstallPlan, entries: Iterable[dict]) -> None:
    lutris_dir = plan.lutris_dir
    games_dir = lutris_dir / "games"
    pga_db = lutris_dir / "pga.db"
    backup_dir = plan.base_dir / "setup-backup" / time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())

    if plan.dry_run:
        for entry in entries:
            print(f"[DRY-RUN] write Lutris YAML {games_dir / (entry['slug'] + '.yml')}")
            print(f"[DRY-RUN] upsert {entry['slug']} in {pga_db}")
        return

    if is_lutris_running():
        raise RuntimeError(msg(plan.lang, "lutris_running"))

    games_dir.mkdir(parents=True, exist_ok=True)
    backup_dir.mkdir(parents=True, exist_ok=True)
    if pga_db.exists():
        shutil.copy2(pga_db, backup_dir / "pga.db.before")

    conn = sqlite3.connect(pga_db)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS games ("
        "id INTEGER PRIMARY KEY, name TEXT, sortname TEXT, slug TEXT, installer_slug TEXT, "
        "parent_slug TEXT, platform TEXT, runner TEXT, executable TEXT, directory TEXT, "
        "updated DATETIME, lastplayed INTEGER, installed INTEGER, installed_at INTEGER, "
        "year INTEGER, configpath TEXT, has_custom_banner INTEGER, has_custom_icon INTEGER, "
        "has_custom_coverart_big INTEGER, playtime REAL, service TEXT, service_id TEXT, discord_id TEXT)"
    )

    now_ts = int(time.time())
    for entry in entries:
        slug = entry["slug"]
        yml_path = games_dir / f"{slug}.yml"
        if yml_path.exists():
            shutil.copy2(yml_path, backup_dir / f"{slug}.yml.before")
        yml_path.write_text(dump_simple_yaml(entry["yaml"]) + "\n", encoding="utf-8")

        existing = conn.execute("SELECT id FROM games WHERE slug = ?", (slug,)).fetchone()
        if existing:
            conn.execute(
                "UPDATE games SET name = ?, executable = ?, directory = ?, configpath = ?, installed = 1 WHERE id = ?",
                (entry["name"], entry["executable"], entry["directory"], slug, existing[0]),
            )
        else:
            conn.execute(
                "INSERT INTO games (name, slug, platform, runner, executable, directory, installed, installed_at, configpath) "
                "VALUES (?, ?, 'Windows', 'wine', ?, ?, 1, ?, ?)",
                (entry["name"], slug, entry["executable"], entry["directory"], now_ts, slug),
            )

    conn.commit()
    conn.close()


def ensure_runner_symlink(lutris_dir: pathlib.Path, runner_name: str, target_dir: pathlib.Path, dry_run: bool = False) -> None:
    link = lutris_dir / "runners" / "wine" / runner_name
    if dry_run:
        print(f"[DRY-RUN] symlink runner {link} -> {target_dir}")
        return
    link.parent.mkdir(parents=True, exist_ok=True)
    if link.is_symlink():
        if os.readlink(link) == str(target_dir):
            return
        link.unlink()
    elif link.exists():
        raise RuntimeError(f"Runner path already exists and is not a symlink: {link}")
    link.symlink_to(target_dir)


def prepare_runners(plan: InstallPlan) -> tuple[pathlib.Path | None, pathlib.Path | None]:
    runners_root = plan.base_dir / "runners"
    downloads_dir = plan.base_dir / "downloads"
    soda_runner: pathlib.Path | None = None
    ge_runner: pathlib.Path | None = None

    if plan.mode in ("both", "wc3-only"):
        soda_runner = runners_root / SODA_RUNNER_NAME
        if not soda_runner.exists() and plan.download_runners:
            archive = downloads_dir / SODA_TARBALL_NAME
            if not archive.exists():
                download_file(SODA_TARBALL_URL, archive, dry_run=plan.dry_run)
            extracted = safe_extract_tar(archive, runners_root, dry_run=plan.dry_run)
            if not plan.dry_run and extracted != soda_runner:
                if soda_runner.exists():
                    shutil.rmtree(soda_runner)
                extracted.rename(soda_runner)
        patch_status = apply_crypt32_certfix(
            soda_runner / "lib/wine/x86_64-windows/crypt32.dll",
            dry_run=plan.dry_run,
        )
        print(f"Soda crypt32.dll certfix: {patch_status}")
        ensure_runner_symlink(plan.lutris_dir, SODA_RUNNER_NAME, soda_runner, dry_run=plan.dry_run)

    if plan.mode in ("both", "w3c-only"):
        ge_runner = runners_root / GE_W3C_RUNNER_NAME
        if not ge_runner.exists() and plan.download_runners:
            sums_file = downloads_dir / "SHA256SUMS"
            archive = downloads_dir / GE_W3C_TARBALL_NAME
            download_file(GE_W3C_SHA256SUMS_URL, sums_file, dry_run=plan.dry_run)
            if not archive.exists():
                download_file(GE_W3C_TARBALL_URL, archive, dry_run=plan.dry_run)
            if not plan.dry_run and sums_file.exists():
                sums = parse_sha256sums(sums_file.read_text(encoding="utf-8"))
                expected = sums.get(GE_W3C_TARBALL_NAME)
                if expected:
                    actual = sha256_file(archive)
                    if actual != expected:
                        raise RuntimeError(f"SHA-256 mismatch for {archive}: {actual} != {expected}")
                    print(f"Verified SHA-256 for {GE_W3C_TARBALL_NAME}")
            extracted = safe_extract_tar(archive, runners_root, dry_run=plan.dry_run)
            if not plan.dry_run and extracted != ge_runner:
                if ge_runner.exists():
                    shutil.rmtree(ge_runner)
                extracted.rename(ge_runner)
        ensure_runner_symlink(plan.lutris_dir, GE_W3C_RUNNER_NAME, ge_runner, dry_run=plan.dry_run)

    return soda_runner, ge_runner


def prepare_installers(plan: InstallPlan) -> tuple[pathlib.Path | None, pathlib.Path | None, pathlib.Path | None]:
    downloads_dir = plan.base_dir / "downloads"
    bnet_installer: pathlib.Path | None = downloads_dir / "Battle.net-Setup.exe"
    webview2_installer: pathlib.Path | None = (
        downloads_dir / WEBVIEW2_SETUP_NAME if plan.mode in ("both", "w3c-only") else None
    )
    w3c_installer: pathlib.Path | None = (
        downloads_dir / W3C_SETUP_NAME if plan.mode in ("both", "w3c-only") else None
    )

    if plan.download_installers:
        if bnet_installer is not None and not bnet_installer.exists():
            download_file(BATTLENET_SETUP_URL, bnet_installer, dry_run=plan.dry_run)
        if webview2_installer is not None and not webview2_installer.exists():
            download_file(WEBVIEW2_SETUP_URL, webview2_installer, dry_run=plan.dry_run)
        if w3c_installer is not None and not w3c_installer.exists():
            download_file(W3C_SETUP_URL, w3c_installer, dry_run=plan.dry_run)

    return bnet_installer, webview2_installer, w3c_installer


def is_webview2_installed(prefix_dir: pathlib.Path) -> str | None:
    app_dir = prefix_dir / "drive_c/Program Files (x86)/Microsoft/EdgeWebView/Application"
    if not app_dir.is_dir():
        return None
    versions = sorted([p.name for p in app_dir.iterdir() if p.is_dir() and re.match(r"^\d+\.", p.name)])
    return versions[-1] if versions else None


def run_pending_installers(
    plan: InstallPlan,
    soda_prefix: pathlib.Path,
    ge_prefix: pathlib.Path,
    soda_runner: pathlib.Path | None,
    ge_runner: pathlib.Path | None,
    bnet_installer: pathlib.Path | None,
    webview2_installer: pathlib.Path | None,
    w3c_installer: pathlib.Path | None,
) -> None:
    if not plan.run_installers:
        return

    if plan.mode in ("both", "wc3-only") and soda_runner is not None and bnet_installer is not None:
        soda_bnet = soda_prefix / "drive_c/Program Files (x86)/Battle.net/Battle.net.exe"
        if not soda_bnet.exists():
            if plan.dry_run:
                print(f"[DRY-RUN] run {soda_runner / 'bin/wine'} {bnet_installer} in {soda_prefix}")
            elif bnet_installer.exists() and (soda_runner / "bin/wine").exists():
                env = os.environ.copy()
                env["WINEPREFIX"] = str(soda_prefix)
                env["WINENTSYNC"] = "1"
                env["WINE_SIMULATE_WRITECOPY"] = "1"
                subprocess.run([str(soda_runner / "bin/wine"), str(bnet_installer)], env=env, check=True)

    if plan.mode in ("both", "w3c-only") and ge_runner is not None:
        if not plan.dry_run and not shutil.which("umu-run"):
            raise RuntimeError("umu-run is required to launch GE-Proton installers (install umu-launcher).")
        env = umu_env_for_prefix(ge_prefix, ge_runner)
        if webview2_installer is not None and not is_webview2_installed(ge_prefix):
            if plan.dry_run:
                print(f"[DRY-RUN] run umu-run {webview2_installer} in {ge_prefix}")
            elif webview2_installer.exists():
                subprocess.run(["umu-run", str(webview2_installer)], env=env, check=True)
        ge_bnet = ge_prefix / "drive_c/Program Files (x86)/Battle.net/Battle.net.exe"
        if bnet_installer is not None and not ge_bnet.exists():
            if plan.dry_run:
                print(f"[DRY-RUN] run umu-run {bnet_installer} in {ge_prefix}")
            elif bnet_installer.exists():
                subprocess.run(["umu-run", str(bnet_installer)], env=env, check=True)
        ge_w3c = ge_prefix / "drive_c/Program Files/W3Champions/W3Champions.exe"
        if w3c_installer is not None and not ge_w3c.exists():
            if plan.dry_run:
                print(f"[DRY-RUN] run umu-run msiexec /i {w3c_installer} in {ge_prefix}")
            elif w3c_installer.exists():
                subprocess.run(["umu-run", "msiexec", "/i", str(w3c_installer)], env=env, check=True)


def execute_plan(plan: InstallPlan) -> None:
    if plan.dry_run:
        print(msg(plan.lang, "dry_run_note"))

    soda_prefix = plan.base_dir / "warcraft-soda" / "prefix"
    ge_prefix = plan.base_dir / "w3champions-ge" / "prefix"
    dxvk_conf: pathlib.Path | None = None

    if plan.hybrid_gpu:
        dxvk_conf = plan.base_dir / "dxvk-hybrid-gpu.conf"
        write_dxvk_hybrid_conf(dxvk_conf, plan.igpu_filter, plan.dgpu_filter, dry_run=plan.dry_run)

    soda_runner, ge_runner = prepare_runners(plan)
    bnet_installer, webview2_installer, w3c_installer = prepare_installers(plan)

    username = getpass.getuser()

    if plan.mode in ("both", "wc3-only"):
        if not plan.dry_run:
            soda_prefix.mkdir(parents=True, exist_ok=True)
        if plan.init_prefixes and soda_runner is not None and (
            (plan.dry_run and plan.download_runners) or (soda_runner / "bin" / "wine").exists()
        ):
            init_wine_prefix(soda_prefix, soda_runner, is_proton=False, dry_run=plan.dry_run)
        prefix_crypt32 = soda_prefix / "drive_c/windows/system32/crypt32.dll"
        if prefix_crypt32.exists() and not prefix_crypt32.is_symlink():
            prefix_status = apply_crypt32_certfix(prefix_crypt32, dry_run=plan.dry_run)
            print(f"Soda prefix crypt32.dll certfix: {prefix_status}")
        ensure_user_reg_overrides(soda_prefix / "user.reg", dry_run=plan.dry_run)
        if plan.existing_wc3_dir is not None:
            link_shared_game_dir(
                plan.existing_wc3_dir,
                soda_prefix / "drive_c/Program Files (x86)/Warcraft III",
                dry_run=plan.dry_run,
            )

    if plan.mode in ("both", "w3c-only"):
        if not plan.dry_run:
            ge_prefix.mkdir(parents=True, exist_ok=True)
        if plan.init_prefixes and ge_runner is not None and (
            (plan.dry_run and plan.download_runners)
            or (ge_runner / "proton").exists()
            or (ge_runner / "files" / "bin" / "wine").exists()
        ):
            init_wine_prefix(ge_prefix, ge_runner, is_proton=True, dry_run=plan.dry_run)
        ensure_user_reg_overrides(ge_prefix / "user.reg", dry_run=plan.dry_run)
        ge_user_dir = resolve_ge_user_profile(ge_prefix, username, dry_run=plan.dry_run)
        update_battlenet_config(
            ge_user_dir / "AppData/Roaming/Battle.net/Battle.net.config",
            dry_run=plan.dry_run,
        )
        deploy_w3c_launchers(ge_prefix, dry_run=plan.dry_run)

        if plan.existing_wc3_dir is not None:
            link_shared_game_dir(
                plan.existing_wc3_dir,
                ge_prefix / "drive_c/Program Files (x86)/Warcraft III",
                dry_run=plan.dry_run,
            )
        elif plan.mode == "both":
            wc3_source = soda_prefix / "drive_c/Program Files (x86)/Warcraft III"
            if not plan.dry_run:
                wc3_source.mkdir(parents=True, exist_ok=True)
            link_shared_game_dir(
                wc3_source,
                ge_prefix / "drive_c/Program Files (x86)/Warcraft III",
                dry_run=plan.dry_run,
            )

    run_pending_installers(
        plan,
        soda_prefix,
        ge_prefix,
        soda_runner,
        ge_runner,
        bnet_installer,
        webview2_installer,
        w3c_installer,
    )

    # Re-ensure user.reg / Battle.net.config after installers may have touched them.
    if plan.run_installers and not plan.dry_run and plan.mode in ("both", "w3c-only"):
        ensure_user_reg_overrides(ge_prefix / "user.reg", dry_run=False)
        ge_user_dir = resolve_ge_user_profile(ge_prefix, username, dry_run=False)
        update_battlenet_config(ge_user_dir / "AppData/Roaming/Battle.net/Battle.net.config", dry_run=False)

    entries = build_lutris_entries(plan, soda_prefix, ge_prefix, dxvk_conf)
    if plan.register_lutris:
        register_lutris_entries(plan, entries)

    print(msg(plan.lang, "done_header"))
    for entry in entries:
        print(f"  - {entry['name']} ({entry['slug']}) -> {entry['directory']}")
    bnet_str = str(bnet_installer) if bnet_installer else "<Battle.net-Setup.exe>"
    wv2_str = str(webview2_installer) if webview2_installer else f"<{WEBVIEW2_SETUP_NAME}>"
    w3c_str = str(w3c_installer) if w3c_installer else f"<{W3C_SETUP_NAME}>"
    umu_prefix_env = (
        f"WINEPREFIX='{ge_prefix}' PROTONPATH='{ge_runner}' "
        "PROTON_NO_NTSYNC=0 WINENTSYNC=1 WINE_SIMULATE_WRITECOPY=1 GAMEID=umu-default"
    )
    shared_wc3 = plan.mode == "both" or plan.existing_wc3_dir is not None

    if plan.lang == "es":
        print("\nSiguientes pasos manuales:")
        step = 1
        if plan.mode in ("both", "wc3-only"):
            print(
                f"  {step}. Instala Battle.net en el prefijo Soda si aún no existe:\n"
                f"     WINEPREFIX='{soda_prefix}' '{soda_runner}/bin/wine' '{bnet_str}'"
            )
            step += 1
            print(
                f"  {step}. Abre Lutris y ejecuta 'Battle.net (W3C Lutris)' para iniciar sesión e instalar "
                "Warcraft III en C:\\Program Files (x86)\\Warcraft III."
            )
            step += 1
            print(f"  {step}. Comprueba 'Warcraft III (Lutris)' hasta el menú principal.")
            step += 1
        if plan.mode in ("both", "w3c-only"):
            print(
                f"  {step}. Instala Microsoft Edge WebView2 Runtime (OBLIGATORIO para W3Champions 1.6.x), "
                "Battle.net y W3Champions MSI en el prefijo GE si aún no existen:\n"
                f"     {umu_prefix_env} umu-run '{wv2_str}'\n"
                f"     {umu_prefix_env} umu-run '{bnet_str}'\n"
                f"     {umu_prefix_env} umu-run msiexec /i '{w3c_str}'"
            )
            step += 1
            if shared_wc3:
                print(
                    f"  {step}. Abre 'Battle.net (GE-W3C)' en Lutris, inicia sesión, ve a Warcraft III y pulsa "
                    "'Buscar el juego' ('Locate the game') -> C:\\Program Files (x86)\\Warcraft III "
                    "(registra la ruta para FLO sin re-descargar los ~33 GiB)."
                )
            else:
                print(
                    f"  {step}. Abre 'Battle.net (GE-W3C)' en Lutris, inicia sesión e instala Warcraft III en "
                    "C:\\Program Files (x86)\\Warcraft III."
                )
            step += 1
            print(
                f"  {step}. Lanza 'W3Champions (GE-W3C)' desde Lutris (sin ventana cmd.exe si elegiste VBS). "
                "Si algo falla, ejecuta: python3 wc3_lutris.py --doctor"
            )
    else:
        print("\nNext manual steps:")
        step = 1
        if plan.mode in ("both", "wc3-only"):
            print(
                f"  {step}. Install Battle.net in the Soda prefix if not already installed:\n"
                f"     WINEPREFIX='{soda_prefix}' '{soda_runner}/bin/wine' '{bnet_str}'"
            )
            step += 1
            print(
                f"  {step}. Open Lutris and run 'Battle.net (W3C Lutris)' to sign in and install "
                "Warcraft III into C:\\Program Files (x86)\\Warcraft III."
            )
            step += 1
            print(f"  {step}. Verify 'Warcraft III (Lutris)' reaches the main menu.")
            step += 1
        if plan.mode in ("both", "w3c-only"):
            print(
                f"  {step}. Install Microsoft Edge WebView2 Runtime (REQUIRED for W3Champions 1.6.x), "
                "Battle.net, and the W3Champions MSI in the GE prefix if not already installed:\n"
                f"     {umu_prefix_env} umu-run '{wv2_str}'\n"
                f"     {umu_prefix_env} umu-run '{bnet_str}'\n"
                f"     {umu_prefix_env} umu-run msiexec /i '{w3c_str}'"
            )
            step += 1
            if shared_wc3:
                print(
                    f"  {step}. Open 'Battle.net (GE-W3C)' in Lutris, sign in, select Warcraft III, and click "
                    "'Locate the game' -> C:\\Program Files (x86)\\Warcraft III "
                    "(registers the path for Battle.net + FLO without re-downloading ~33 GiB)."
                )
            else:
                print(
                    f"  {step}. Open 'Battle.net (GE-W3C)' in Lutris, sign in, and install Warcraft III into "
                    "C:\\Program Files (x86)\\Warcraft III."
                )
            step += 1
            print(
                f"  {step}. Launch 'W3Champions (GE-W3C)' from Lutris (no cmd.exe console window when VBS is enabled). "
                "To verify your setup anytime, run: python3 wc3_lutris.py --doctor"
            )


def _extract_yaml_prefix(yml_path: pathlib.Path) -> pathlib.Path | None:
    if not yml_path.is_file():
        return None
    for line in yml_path.read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.match(r"^\s+prefix:\s*(.+?)\s*$", line)
        if m:
            raw = m.group(1).strip().strip("'\"")
            if raw:
                return pathlib.Path(raw).expanduser()
    return None


def _check_reg_section_value(reg_path: pathlib.Path, section_prefix: str, key: str) -> str | None:
    if not reg_path.is_file():
        return None
    lines = reg_path.read_text(encoding="utf-8", errors="replace").splitlines()
    for idx, line in enumerate(lines):
        if line.startswith(section_prefix):
            end = idx + 1
            while end < len(lines) and not lines[end].startswith("["):
                m = re.match(rf'^"{re.escape(key)}"="([^"]*)"$', lines[end])
                if m:
                    return m.group(1)
                end += 1
            return ""
    return None


def run_doctor(
    base_dir: pathlib.Path,
    lutris_dir: pathlib.Path,
    soda_prefix_override: pathlib.Path | None = None,
    ge_prefix_override: pathlib.Path | None = None,
    drm_root: pathlib.Path = pathlib.Path("/sys/class/drm"),
) -> int:
    """Read-only diagnostic check for Warcraft III + W3Champions on Lutris."""
    failures = 0
    warnings = 0

    def report(level: str, label: str, detail: str) -> None:
        nonlocal failures, warnings
        if level == "FAIL":
            failures += 1
        elif level == "WARN":
            warnings += 1
        print(f"  [{level:<4}] {label}: {detail}")

    print("=== Warcraft III / W3Champions Lutris Doctor (Read-Only) ===")
    print(f"System : {platform.system()} {platform.release()} | Python {platform.python_version()}")

    is_hybrid, igpu, dgpu = detect_gpus(drm_root)
    gpu_desc = f"hybrid (iGPU={igpu}, dGPU={dgpu})" if is_hybrid else f"single/non-hybrid (igpu={igpu}, dgpu={dgpu})"
    print(f"GPU    : {gpu_desc}")

    print("\n[Host Tools & Kernel]")
    for tool in ("lutris", "umu-run", "vulkaninfo"):
        found = shutil.which(tool)
        if found:
            report("OK", tool, found)
        else:
            lvl = "WARN" if tool == "vulkaninfo" else "FAIL"
            report(lvl, tool, "not found in PATH")
    if pathlib.Path("/dev/ntsync").exists():
        report("OK", "/dev/ntsync", "present (ntsync kernel module active)")
    else:
        report("WARN", "/dev/ntsync", "not present (kernel < 6.14 or ntsync module not loaded)")

    print("\n[Lutris Runners]")
    runners_dir = lutris_dir / "runners" / "wine"
    soda_runner = runners_dir / SODA_RUNNER_NAME
    if soda_runner.exists():
        dll = soda_runner / "lib/wine/x86_64-windows/crypt32.dll"
        if dll.exists():
            digest = sha256_file(dll)
            if digest == CRYPT32_AFTER_SHA256:
                report("OK", SODA_RUNNER_NAME, f"{soda_runner.resolve()} (crypt32.dll certfix verified)")
            elif digest == CRYPT32_BEFORE_SHA256:
                report("FAIL", SODA_RUNNER_NAME, "crypt32.dll is UNPATCHED (will hit 'Please check your VPN')")
            else:
                report("WARN", SODA_RUNNER_NAME, f"unexpected crypt32.dll SHA-256: {digest[:16]}...")
        else:
            report("FAIL", SODA_RUNNER_NAME, f"missing {dll}")
    else:
        report("INFO", SODA_RUNNER_NAME, "not installed (only needed for Soda normal-WC3 mode)")

    ge_runner = runners_dir / GE_W3C_RUNNER_NAME
    if ge_runner.exists():
        report("OK", GE_W3C_RUNNER_NAME, str(ge_runner.resolve()))
    else:
        report("WARN", GE_W3C_RUNNER_NAME, f"not found in {runners_dir}")

    # Resolve prefixes: explicit flag -> base_dir default -> Lutris YAML auto-discovery.
    games_dir = lutris_dir / "games"
    soda_prefix = soda_prefix_override or (base_dir / "warcraft-soda" / "prefix")
    if not soda_prefix.exists():
        discovered = _extract_yaml_prefix(games_dir / "warcraft-iii-lutris.yml")
        if discovered and discovered.exists():
            soda_prefix = discovered

    ge_prefix = ge_prefix_override or (base_dir / "w3champions-ge" / "prefix")
    if not ge_prefix.exists():
        discovered = _extract_yaml_prefix(games_dir / "w3champions-ge-lutris.yml")
        if discovered and discovered.exists():
            ge_prefix = discovered

    username = getpass.getuser()

    if soda_prefix.exists():
        print(f"\n[Soda Prefix] {soda_prefix}")
        report("OK" if (soda_prefix / "system.reg").exists() else "FAIL", "system.reg", "initialized" if (soda_prefix / "system.reg").exists() else "missing (run wineboot -u)")
        prefix_dll = soda_prefix / "drive_c/windows/system32/crypt32.dll"
        if prefix_dll.exists():
            d = sha256_file(prefix_dll)
            if d == CRYPT32_AFTER_SHA256:
                report("OK", "prefix crypt32.dll", "matches patched certfix SHA-256")
            else:
                report("FAIL", "prefix crypt32.dll", f"SHA-256 mismatch ({d[:16]}...); sync from patched Soda runner")
        bb_ver = _check_reg_section_value(soda_prefix / "user.reg", "[Software\\\\Wine\\\\AppDefaults\\\\BlizzardBrowser.exe]", "Version")
        report("OK" if bb_ver == "win10" else "FAIL", "BlizzardBrowser.exe", f"Version={bb_ver!r} (expected 'win10')")
        wc3_exe = soda_prefix / "drive_c/Program Files (x86)/Warcraft III/_retail_/x86_64/Warcraft III.exe"
        report("OK" if wc3_exe.exists() else "WARN", "Warcraft III.exe", str(wc3_exe) if wc3_exe.exists() else "not installed yet")

    if ge_prefix.exists():
        print(f"\n[GE-Proton W3C Prefix] {ge_prefix}")
        if soda_prefix.exists() and ge_prefix.resolve() == soda_prefix.resolve():
            report("FAIL", "Prefix isolation", "Soda and GE-Proton point to the SAME prefix directory! Separate them immediately.")
        report("OK" if (ge_prefix / "system.reg").exists() else "FAIL", "system.reg", "initialized" if (ge_prefix / "system.reg").exists() else "missing (run umu-run wineboot -u)")
        report("OK" if (ge_prefix / "drive_c/windows/system32/wscript.exe").exists() else "WARN", "wscript.exe", "present" if (ge_prefix / "drive_c/windows/system32/wscript.exe").exists() else "missing (needed for silent .vbs launcher)")

        default_ver = _check_reg_section_value(ge_prefix / "user.reg", "[Software\\\\Wine]", "Version")
        if default_ver == "win11":
            report("FAIL", "Default Windows version", "win11 causes a white screen in W3Champions! Switch prefix back to win10.")
        else:
            report("OK", "Default Windows version", default_ver or "default (win10)")

        wv_ver_reg = _check_reg_section_value(ge_prefix / "user.reg", "[Software\\\\Wine\\\\AppDefaults\\\\msedgewebview2.exe]", "Version")
        report("OK" if wv_ver_reg == "win7" else "FAIL", "msedgewebview2.exe AppDefault", f"Version={wv_ver_reg!r} (expected 'win7' to avoid white screen)")

        wv2_installed = is_webview2_installed(ge_prefix)
        if wv2_installed:
            report("OK", "WebView2 Runtime", f"installed (v{wv2_installed})")
        else:
            report("FAIL", "WebView2 Runtime", f"NOT installed! Download {WEBVIEW2_SETUP_URL} and install in GE prefix.")

        ge_bnet = ge_prefix / "drive_c/Program Files (x86)/Battle.net/Battle.net.exe"
        report("OK" if ge_bnet.exists() else "FAIL", "Battle.net.exe", "installed" if ge_bnet.exists() else "missing in GE prefix")

        ge_user_dir = resolve_ge_user_profile(ge_prefix, username, dry_run=True)
        bnet_cfg = ge_user_dir / "AppData/Roaming/Battle.net/Battle.net.config"
        if bnet_cfg.is_file():
            try:
                cfg_data = json.loads(bnet_cfg.read_text(encoding="utf-8"))
                behavior = cfg_data.get("Client", {}).get("GameLaunchWindowBehavior")
                if behavior == "0":
                    report("OK", "Battle.net.config", "Client.GameLaunchWindowBehavior = '0' (stays open for handoff)")
                else:
                    report("FAIL", "Battle.net.config", f"Client.GameLaunchWindowBehavior = {behavior!r} (must be '0' or W3C reports 'Battle.net is not running')")
            except Exception as exc:
                report("WARN", "Battle.net.config", f"could not parse JSON: {exc}")
        else:
            report("WARN", "Battle.net.config", f"not found at {bnet_cfg} (open Battle.net once or re-run installer)")

        wc3_dir = ge_prefix / "drive_c/Program Files (x86)/Warcraft III"
        wc3_exe = wc3_dir / "_retail_/x86_64/Warcraft III.exe"
        if wc3_dir.is_symlink() and not wc3_dir.exists():
            report("FAIL", "Warcraft III symlink", f"BROKEN symlink -> {os.readlink(wc3_dir)}")
        elif wc3_exe.exists():
            extra = f" (symlink -> {os.readlink(wc3_dir)})" if wc3_dir.is_symlink() else ""
            report("OK", "Warcraft III.exe", f"found{extra}")
        else:
            report("FAIL", "Warcraft III.exe", f"not found at {wc3_exe}")

        install_loc = _check_reg_section_value(
            ge_prefix / "system.reg",
            "[Software\\\\Wow6432Node\\\\Microsoft\\\\Windows\\\\CurrentVersion\\\\Uninstall\\\\Warcraft III]",
            "InstallLocation",
        )
        if install_loc:
            report("OK", "WC3 Registry (FLO)", f"InstallLocation={install_loc}")
        else:
            report(
                "FAIL",
                "WC3 Registry (FLO)",
                "Missing Uninstall\\Warcraft III key! Causes 'tauri_plugin_flo::platform: Failed to resolve Warcraft III installation'. "
                "Open Battle.net in this prefix and click 'Locate the game' -> C:\\Program Files (x86)\\Warcraft III.",
            )

        ge_w3c = ge_prefix / "drive_c/Program Files/W3Champions/W3Champions.exe"
        report("OK" if ge_w3c.exists() else "FAIL", "W3Champions.exe", "installed" if ge_w3c.exists() else "missing (install W3Champions MSI)")

        w3c_json = ge_user_dir / "AppData/Roaming/W3Champions/W3Champions.json"
        if w3c_json.is_file():
            try:
                j = json.loads(w3c_json.read_text(encoding="utf-8"))
                gp = j.get("gameInstallationPath")
                report("OK" if gp else "WARN", "W3Champions.json", f"gameInstallationPath={gp!r}")
            except Exception as exc:
                report("WARN", "W3Champions.json", f"parse error: {exc}")

        for helper in ("w3champions-lutris.cmd", "w3champions-launch.vbs"):
            hp = ge_prefix / "drive_c" / helper
            if not hp.is_file():
                report("WARN", helper, "missing in drive_c")
            elif b"\r\n" not in hp.read_bytes():
                report("WARN", helper, "missing CRLF line endings")
            else:
                report("OK", helper, "present (CRLF)")

    print("\n[Lutris YAML Configs]")
    found_any_yml = False
    for slug, is_proton in (
        ("warcraft-iii-lutris", False),
        ("battlenet-w3c-lutris", False),
        ("w3champions-ge-lutris", True),
        ("battlenet-ge-w3c-lutris", True),
    ):
        yml_path = games_dir / f"{slug}.yml"
        if not yml_path.is_file():
            continue
        found_any_yml = True
        text = yml_path.read_text(encoding="utf-8", errors="replace")
        issues: list[str] = []
        if is_proton:
            if "dxvk_version:" in text or "vkd3d_version:" in text:
                issues.append("must not set dxvk_version/vkd3d_version on Proton entry")
            if re.search(r"^\s+Desktop:\s*true\b", text, re.MULTILINE):
                issues.append("Desktop must be false on Proton entry")
            if "W3C_SHARED_QUERY:" not in text:
                issues.append("missing W3C_SHARED_QUERY: '1'")
            if "PROTON_NO_NTSYNC:" not in text:
                issues.append("missing PROTON_NO_NTSYNC: '0'")
            if "WINE_SIMULATE_WRITECOPY:" not in text:
                issues.append("missing WINE_SIMULATE_WRITECOPY: '1'")
        if not is_hybrid and "__GLX_VENDOR_LIBRARY_NAME: mesa" in text and dgpu == "NVIDIA":
            issues.append("__GLX_VENDOR_LIBRARY_NAME: mesa set on non-hybrid NVIDIA system")
        if issues:
            report("FAIL", f"{slug}.yml", "; ".join(issues))
        else:
            report("OK", f"{slug}.yml", "valid")
    if not found_any_yml:
        report("INFO", "Lutris YAMLs", f"no generated Warcraft/W3C YAMLs found in {games_dir}")

    print(f"\nSummary: {failures} failure(s), {warnings} warning(s).")
    return 1 if failures else 0


def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Warcraft III & W3Champions Lutris installer/configurator & doctor")
    p.add_argument("--doctor", action="store_true", help="Run read-only diagnostics on system, prefixes, and Lutris configs")
    p.add_argument("--soda-prefix", help="Explicit Soda prefix path (for --doctor)")
    p.add_argument("--ge-prefix", help="Explicit GE-Proton W3C prefix path (for --doctor)")
    p.add_argument("--lang", choices=("es", "en"), help="UI language (es or en)")
    p.add_argument("--non-interactive", action="store_true", help="Run without interactive prompts")
    p.add_argument("--mode", choices=("both", "wc3-only", "w3c-only"), default="both")
    p.add_argument("--base-dir", help="Base directory for prefixes, runners, and configs")
    p.add_argument("--lutris-dir", default="~/.local/share/lutris", help="Lutris data directory")
    p.add_argument("--existing-wc3-dir", help="Existing Warcraft III install folder to share via symlink")
    p.add_argument("--hybrid-gpu", choices=("auto", "on", "off"), default="auto")
    p.add_argument("--igpu-filter", help="DXVK filter string for launchers (e.g. Intel, AMD)")
    p.add_argument("--dgpu-filter", help="DXVK filter string for Warcraft III & BlizzardBrowser (e.g. NVIDIA)")
    p.add_argument("--silent-vbs", dest="silent_vbs", action="store_true", default=True)
    p.add_argument("--no-silent-vbs", dest="silent_vbs", action="store_false")
    p.add_argument("--download", dest="download", action="store_true", default=True)
    p.add_argument("--no-download", dest="download", action="store_false")
    p.add_argument("--download-installers", dest="download_installers", action="store_true", default=False)
    p.add_argument("--no-download-installers", dest="download_installers", action="store_false")
    p.add_argument("--run-installers", dest="run_installers", action="store_true", default=False)
    p.add_argument("--no-run-installers", dest="run_installers", action="store_false")
    p.add_argument("--init-prefixes", dest="init_prefixes", action="store_true", default=True)
    p.add_argument("--no-init-prefixes", dest="init_prefixes", action="store_false")
    p.add_argument("--register-lutris", dest="register_lutris", action="store_true", default=True)
    p.add_argument("--no-register-lutris", dest="register_lutris", action="store_false")
    p.add_argument("--dxvk-dir", help="Explicit DXVK directory path for Soda entries")
    p.add_argument("--vkd3d-dir", help="Explicit VKD3D-Proton directory path for Soda entries")
    p.add_argument("--dry-run", action="store_true", help="Print planned changes without modifying disk")
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    if args.doctor:
        base_dir = pathlib.Path(args.base_dir or (pathlib.Path.home() / "Games" / "warcraft-lutris")).expanduser()
        lutris_dir = pathlib.Path(args.lutris_dir).expanduser()
        soda_override = pathlib.Path(args.soda_prefix).expanduser() if args.soda_prefix else None
        ge_override = pathlib.Path(args.ge_prefix).expanduser() if args.ge_prefix else None
        return run_doctor(base_dir, lutris_dir, soda_override, ge_override)

    plan = plan_from_args(args) if args.non_interactive else prompt_interactive(args)
    try:
        execute_plan(plan)
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
