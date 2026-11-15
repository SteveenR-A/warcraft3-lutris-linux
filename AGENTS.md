# AGENTS.md — AI Agent Runbook (Warcraft III + W3Champions on Lutris)

Read [docs/ai-installer-guide.md](docs/ai-installer-guide.md) before modifying a user's system.

## Core Invariants (Non-Negotiable)

1. **Never mix Wine/Soda and Proton/umu DLLs in the same `prefix/` directory.**
   - `warcraft-soda/prefix` runs **only** with `soda-11.0-10-wc3-certfix` (`wine`).
   - `w3champions-ge/prefix` runs **only** with `GE-Proton11-7-W3C-2` (`umu-run`).
   - Share **only** `drive_c/Program Files (x86)/Warcraft III` via symlink across prefixes.

2. **Never modify `~/.local/share/lutris/pga.db` while Lutris is running.**
   - Check `pgrep -x lutris` / `pgrep -f /usr/bin/lutris` first.
   - Always back up `pga.db` and any existing YAML files in `~/.local/share/lutris/games/` before editing.

3. **Respect Proton vs Wine YAML rules in Lutris.**
   - On `GE-Proton11-7-W3C-2` entries: set `Desktop: false`, `PROTON_NO_NTSYNC: '0'`, `WINENTSYNC: '1'`, `W3C_SHARED_QUERY: '1'`, `WINE_SIMULATE_WRITECOPY: '1'`. **Do not** set `dxvk_version` or `vkd3d_version` on Proton entries (Proton manages its own DXVK/VKD3D).
   - On Soda entries: set explicit `dxvk_version` and `vkd3d_version` paths plus `overrides: {locationapi: d}`.

4. **Required prefix overrides & configs:**
   - Wine `user.reg` (`AppDefaults`): `BlizzardBrowser.exe` -> `"Version"="win10"`, `msedgewebview2.exe` -> `"Version"="win7"`.
   - `Battle.net.config` (`Client.GameLaunchWindowBehavior = "0"`): keeps Battle.net open so W3Champions can trigger `battlenet_handoff`.
   - `soda-11.0-10` `crypt32.dll` 1-byte patch (`0xef -> 0xe7` at offset `245101`): **only** apply if pre-patch SHA-256 equals `543e5c5ae1f9ccd15c7792478337c924ac473ee8c5598445a5d8418c41973437`, and verify post-patch SHA-256 `50d8026f4e9d868f0207917b3f84e73812b81822952ccbbac03c8f2290cf7523`.

5. **Hybrid GPU & Desktop safety:**
   - Keep both Vulkan ICDs visible when using `DXVK_CONFIG_FILE` (do not set `NVIDIA_only` globally if launchers run on iGPU).
   - Never overwrite user desktop dotfiles (e.g. Hyprland config) without explicit user approval; present [templates/hyprland-rules.lua](templates/hyprland-rules.lua) or [templates/hyprland-rules.conf](templates/hyprland-rules.conf) cleanly.

6. **Never delete user game files or prefixes automatically.**
   - Always run `--dry-run` first, confirm paths, and never remove existing prefixes or `Documents/Warcraft III` save/map data without explicit confirmation.
