import hashlib
import io
import json
import pathlib
import sqlite3
import sys
import tarfile
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import wc3_lutris  # noqa: E402


class TestWc3Lutris(unittest.TestCase):
    def test_detect_gpus_hybrid(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            drm = pathlib.Path(tmp)
            (drm / "card0" / "device").mkdir(parents=True)
            (drm / "card1" / "device").mkdir(parents=True)
            (drm / "card0" / "device" / "vendor").write_text("0x10de\n", encoding="utf-8")
            (drm / "card1" / "device" / "vendor").write_text("0x8086\n", encoding="utf-8")
            hybrid, igpu, dgpu = wc3_lutris.detect_gpus(drm)
            self.assertTrue(hybrid)
            self.assertEqual(igpu, "Intel")
            self.assertEqual(dgpu, "NVIDIA")

    def test_update_battlenet_config_preserves_keys(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = pathlib.Path(tmp) / "Battle.net.config"
            cfg.write_text(json.dumps({"Client": {"AutoLogin": "true"}, "Other": 42}), encoding="utf-8")
            wc3_lutris.update_battlenet_config(cfg, dry_run=False)
            loaded = json.loads(cfg.read_text(encoding="utf-8"))
            self.assertEqual(loaded["Client"]["GameLaunchWindowBehavior"], "0")
            self.assertEqual(loaded["Client"]["AutoLogin"], "true")
            self.assertEqual(loaded["Other"], 42)
            self.assertTrue(cfg.with_suffix(".config.bak").exists())

    def test_ensure_user_reg_overrides(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            reg = pathlib.Path(tmp) / "user.reg"
            reg.write_text(
                'WINE REGISTRY Version 2\n\n[Software\\\\Wine\\\\AppDefaults\\\\BlizzardBrowser.exe] 1\n"Version"="win7"\n',
                encoding="utf-8",
            )
            wc3_lutris.ensure_user_reg_overrides(reg, dry_run=False)
            text = reg.read_text(encoding="utf-8")
            self.assertIn('"Version"="win10"', text)
            self.assertIn("msedgewebview2.exe", text)
            self.assertIn('"Version"="win7"', text)

    def test_link_shared_game_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            target = root / "soda" / "Warcraft III"
            target.mkdir(parents=True)
            (target / "marker.txt").write_text("ok", encoding="utf-8")
            link = root / "ge" / "Warcraft III"
            wc3_lutris.link_shared_game_dir(target, link, dry_run=False)
            self.assertTrue(link.is_symlink())
            self.assertTrue((link / "marker.txt").exists())

            non_empty = root / "non_empty"
            non_empty.mkdir()
            (non_empty / "keep").write_text("1", encoding="utf-8")
            with self.assertRaises(RuntimeError):
                wc3_lutris.link_shared_game_dir(target, non_empty, dry_run=False)

    def test_dry_run_makes_no_changes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            base_dir = root / "base"
            lutris_dir = root / "lutris"
            plan = wc3_lutris.InstallPlan(
                lang="en",
                mode="both",
                base_dir=base_dir,
                lutris_dir=lutris_dir,
                existing_wc3_dir=None,
                hybrid_gpu=True,
                igpu_filter="Intel",
                dgpu_filter="NVIDIA",
                silent_vbs=True,
                download_runners=False,
                download_installers=False,
                init_prefixes=False,
                register_lutris=True,
                dxvk_path=None,
                vkd3d_path=None,
                dry_run=True,
            )
            wc3_lutris.execute_plan(plan)
            self.assertFalse(base_dir.exists())
            self.assertFalse(lutris_dir.exists())

    def test_execute_and_register_lutris_without_downloads(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            base_dir = root / "base"
            lutris_dir = root / "lutris"
            plan = wc3_lutris.InstallPlan(
                lang="en",
                mode="both",
                base_dir=base_dir,
                lutris_dir=lutris_dir,
                existing_wc3_dir=None,
                hybrid_gpu=True,
                igpu_filter="Intel",
                dgpu_filter="NVIDIA",
                silent_vbs=True,
                download_runners=False,
                download_installers=False,
                init_prefixes=False,
                register_lutris=True,
                dxvk_path="/opt/dxvk",
                vkd3d_path="/opt/vkd3d",
                dry_run=False,
            )
            with mock.patch.object(wc3_lutris, "is_lutris_running", return_value=False):
                wc3_lutris.execute_plan(plan)

            self.assertTrue((base_dir / "dxvk-hybrid-gpu.conf").exists())
            ge_prefix = base_dir / "w3champions-ge" / "prefix"
            cmd_bytes = (ge_prefix / "drive_c" / "w3champions-lutris.cmd").read_bytes()
            vbs_bytes = (ge_prefix / "drive_c" / "w3champions-launch.vbs").read_bytes()
            self.assertIn(b"\r\n", cmd_bytes)
            self.assertIn(b"\r\n", vbs_bytes)

            w3c_yml = (lutris_dir / "games" / "w3champions-ge-lutris.yml").read_text(encoding="utf-8")
            self.assertIn("GE-Proton11-7-W3C-2", w3c_yml)
            self.assertIn("wscript.exe", w3c_yml)
            self.assertIn("__GLX_VENDOR_LIBRARY_NAME: mesa", w3c_yml)
            self.assertNotIn("dxvk_version", w3c_yml)
            self.assertNotIn("vkd3d_version", w3c_yml)

            ge_bnet_yml = (lutris_dir / "games" / "battlenet-ge-w3c-lutris.yml").read_text(encoding="utf-8")
            self.assertIn("GE-Proton11-7-W3C-2", ge_bnet_yml)
            self.assertIn("Battle.net.exe", ge_bnet_yml)
            self.assertNotIn("dxvk_version", ge_bnet_yml)
            self.assertNotIn("vkd3d_version", ge_bnet_yml)

            conn = sqlite3.connect(lutris_dir / "pga.db")
            slugs = sorted(r[0] for r in conn.execute("SELECT slug FROM games").fetchall())
            conn.close()
            self.assertEqual(
                slugs,
                ["battlenet-ge-w3c-lutris", "battlenet-w3c-lutris", "w3champions-ge-lutris", "warcraft-iii-lutris"],
            )

    def test_w3c_only_standalone_does_not_create_dangling_symlink(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            base_dir = root / "base"
            lutris_dir = root / "lutris"
            plan = wc3_lutris.InstallPlan(
                lang="en",
                mode="w3c-only",
                base_dir=base_dir,
                lutris_dir=lutris_dir,
                existing_wc3_dir=None,
                hybrid_gpu=False,
                igpu_filter="Intel",
                dgpu_filter="NVIDIA",
                silent_vbs=True,
                download_runners=False,
                download_installers=False,
                init_prefixes=False,
                register_lutris=True,
                dxvk_path=None,
                vkd3d_path=None,
                dry_run=False,
            )
            with mock.patch.object(wc3_lutris, "is_lutris_running", return_value=False):
                wc3_lutris.execute_plan(plan)

            wc3_path = base_dir / "w3champions-ge/prefix/drive_c/Program Files (x86)/Warcraft III"
            self.assertFalse(wc3_path.is_symlink())
            self.assertFalse((base_dir / "warcraft-soda").exists())

            w3c_yml = (lutris_dir / "games" / "w3champions-ge-lutris.yml").read_text(encoding="utf-8")
            self.assertNotIn("__GLX_VENDOR_LIBRARY_NAME", w3c_yml)
            self.assertNotIn("DXVK_CONFIG_FILE", w3c_yml)

            conn = sqlite3.connect(lutris_dir / "pga.db")
            slugs = sorted(r[0] for r in conn.execute("SELECT slug FROM games").fetchall())
            conn.close()
            self.assertEqual(slugs, ["battlenet-ge-w3c-lutris", "w3champions-ge-lutris"])

    def test_prepare_installers_uses_official_msi_and_webview2(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            plan = wc3_lutris.InstallPlan(
                lang="en",
                mode="w3c-only",
                base_dir=root / "base",
                lutris_dir=root / "lutris",
                existing_wc3_dir=None,
                hybrid_gpu=False,
                igpu_filter="Intel",
                dgpu_filter="NVIDIA",
                silent_vbs=True,
                download_runners=False,
                download_installers=True,
                init_prefixes=False,
                register_lutris=False,
                dxvk_path=None,
                vkd3d_path=None,
                dry_run=True,
            )
            with mock.patch.object(wc3_lutris, "download_file") as dl:
                bnet, wv2, w3c = wc3_lutris.prepare_installers(plan)
            self.assertEqual(bnet.name, "Battle.net-Setup.exe")
            self.assertEqual(wv2.name, wc3_lutris.WEBVIEW2_SETUP_NAME)
            self.assertEqual(w3c.name, wc3_lutris.W3C_SETUP_NAME)
            urls = [call.args[0] for call in dl.call_args_list]
            self.assertEqual(urls, [wc3_lutris.BATTLENET_SETUP_URL, wc3_lutris.WEBVIEW2_SETUP_URL, wc3_lutris.W3C_SETUP_URL])

    def test_parse_sha256sums_and_certfix_guard(self) -> None:
        sums = wc3_lutris.parse_sha256sums("deadbeef  GE-Proton11-7-W3C.tar.gz\n")
        self.assertEqual(sums["GE-Proton11-7-W3C.tar.gz"], "deadbeef")

        with tempfile.TemporaryDirectory() as tmp:
            fake_dll = pathlib.Path(tmp) / "crypt32.dll"
            fake_dll.write_bytes(b"unexpected")
            res = wc3_lutris.apply_crypt32_certfix(fake_dll, dry_run=False)
            self.assertTrue(res.startswith("skipped_unexpected_sha256:"))

    def test_safe_extract_tar_with_dot_slash_prefix(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            archive = root / "test.tar.gz"
            with tarfile.open(archive, "w:gz") as tf:
                payload = b"hello"
                info = tarfile.TarInfo("./GE-Proton11-7-W3C/proton")
                info.size = len(payload)
                tf.addfile(info, io.BytesIO(payload))
            dest = root / "out"
            extracted = wc3_lutris.safe_extract_tar(archive, dest, dry_run=False)
            self.assertEqual(extracted, dest / "GE-Proton11-7-W3C")
            self.assertTrue((extracted / "proton").exists())

    def test_resolve_ge_user_profile_both_directions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            # 1) Fresh Proton prefix: steamuser is real dir
            p1 = root / "fresh"
            (p1 / "drive_c/users/steamuser").mkdir(parents=True)
            chosen1 = wc3_lutris.resolve_ge_user_profile(p1, "alice", dry_run=False)
            self.assertEqual(chosen1, p1 / "drive_c/users/steamuser")
            self.assertTrue((p1 / "drive_c/users/alice").is_symlink())
            self.assertEqual((p1 / "drive_c/users/alice").resolve(), chosen1.resolve())

            # 2) Cloned Wine prefix: alice is real dir
            p2 = root / "cloned"
            (p2 / "drive_c/users/alice").mkdir(parents=True)
            chosen2 = wc3_lutris.resolve_ge_user_profile(p2, "alice", dry_run=False)
            self.assertEqual(chosen2, p2 / "drive_c/users/alice")
            self.assertTrue((p2 / "drive_c/users/steamuser").is_symlink())
            self.assertEqual((p2 / "drive_c/users/steamuser").resolve(), chosen2.resolve())

    def test_apply_crypt32_certfix_and_prefix_sync(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            before = bytearray(wc3_lutris.CRYPT32_PATCH_OFFSET + 64)
            before[wc3_lutris.CRYPT32_PATCH_OFFSET] = wc3_lutris.CRYPT32_OLD_BYTE
            after = bytearray(before)
            after[wc3_lutris.CRYPT32_PATCH_OFFSET] = wc3_lutris.CRYPT32_NEW_BYTE

            before_sha = hashlib.sha256(before).hexdigest()
            after_sha = hashlib.sha256(after).hexdigest()

            base_dir = root / "base"
            lutris_dir = root / "lutris"
            soda_runner = base_dir / "runners" / wc3_lutris.SODA_RUNNER_NAME / "lib/wine/x86_64-windows"
            soda_runner.mkdir(parents=True)
            runner_dll = soda_runner / "crypt32.dll"
            runner_dll.write_bytes(before)

            soda_prefix_sys32 = base_dir / "warcraft-soda/prefix/drive_c/windows/system32"
            soda_prefix_sys32.mkdir(parents=True)
            prefix_dll = soda_prefix_sys32 / "crypt32.dll"
            prefix_dll.write_bytes(before)

            plan = wc3_lutris.InstallPlan(
                lang="en",
                mode="wc3-only",
                base_dir=base_dir,
                lutris_dir=lutris_dir,
                existing_wc3_dir=None,
                hybrid_gpu=False,
                igpu_filter="Intel",
                dgpu_filter="NVIDIA",
                silent_vbs=True,
                download_runners=False,
                download_installers=False,
                init_prefixes=False,
                register_lutris=False,
                dxvk_path=None,
                vkd3d_path=None,
                dry_run=False,
            )
            with (
                mock.patch.object(wc3_lutris, "CRYPT32_BEFORE_SHA256", before_sha),
                mock.patch.object(wc3_lutris, "CRYPT32_AFTER_SHA256", after_sha),
            ):
                wc3_lutris.execute_plan(plan)

            self.assertEqual(hashlib.sha256(runner_dll.read_bytes()).hexdigest(), after_sha)
            self.assertEqual(hashlib.sha256(prefix_dll.read_bytes()).hexdigest(), after_sha)
            self.assertTrue(prefix_dll.with_suffix(".dll.before-certfix").exists())

    def test_doctor_flags_missing_webview2_flo_registry_and_win11(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            base_dir = root / "base"
            lutris_dir = root / "lutris"
            ge_prefix = base_dir / "w3champions-ge" / "prefix"
            (ge_prefix / "drive_c/users/steamuser/AppData/Roaming/Battle.net").mkdir(parents=True)
            (ge_prefix / "system.reg").write_text("WINE REGISTRY Version 2\n", encoding="utf-8")
            (ge_prefix / "user.reg").write_text(
                'WINE REGISTRY Version 2\n\n[Software\\\\Wine] 1\n"Version"="win11"\n',
                encoding="utf-8",
            )
            (ge_prefix / "drive_c/users/steamuser/AppData/Roaming/Battle.net/Battle.net.config").write_text(
                json.dumps({"Client": {"GameLaunchWindowBehavior": "2"}}),
                encoding="utf-8",
            )

            buf = io.StringIO()
            with (
                mock.patch.object(wc3_lutris.shutil, "which", return_value="/usr/bin/fake"),
                redirect_stdout(buf),
            ):
                rc = wc3_lutris.run_doctor(base_dir, lutris_dir, drm_root=root / "no-drm")
            out = buf.getvalue()
            self.assertEqual(rc, 1)
            self.assertIn("win11 causes a white screen", out)
            self.assertIn("WebView2 Runtime: NOT installed", out)
            self.assertIn("tauri_plugin_flo::platform", out)
            self.assertIn("GameLaunchWindowBehavior", out)

    def test_cli_flags_defaults_and_overrides(self) -> None:
        parser = wc3_lutris.build_arg_parser()
        args_default = parser.parse_args(["--non-interactive"])
        plan_default = wc3_lutris.plan_from_args(args_default)
        self.assertTrue(plan_default.init_prefixes)
        self.assertFalse(plan_default.download_installers)
        self.assertFalse(plan_default.run_installers)

        args_custom = parser.parse_args(
            ["--non-interactive", "--no-init-prefixes", "--download-installers", "--run-installers"]
        )
        plan_custom = wc3_lutris.plan_from_args(args_custom)
        self.assertFalse(plan_custom.init_prefixes)
        self.assertTrue(plan_custom.download_installers)
        self.assertTrue(plan_custom.run_installers)

    def test_interactive_back_and_cancel(self) -> None:
        parser = wc3_lutris.build_arg_parser()
        args = parser.parse_args([])

        # 1) Cancel immediately with '0' at mode menu after choosing Spanish
        with mock.patch("builtins.input", side_effect=["1", "0"]), redirect_stdout(io.StringIO()):
            self.assertIsNone(wc3_lutris.prompt_interactive(args))

        # 2) Go back ('b') from mode -> switch to English ('2'), pick w3c-only ('2'), accept defaults, cancel at confirm ('0')
        answers = ["1", "b", "2", "2", "", "", "", "", "", "", "", "", "0"]
        with (
            mock.patch.object(wc3_lutris, "detect_gpus", return_value=(False, "Intel", "NVIDIA")),
            mock.patch("builtins.input", side_effect=answers),
            redirect_stdout(io.StringIO()),
        ):
            self.assertIsNone(wc3_lutris.prompt_interactive(args))

        # 3) Complete wizard after going back from base_dir to mode
        answers_ok = ["2", "1", "b", "2", "/tmp/wc3-test", "", "n", "y", "n", "n", "n", "y"]
        with (
            mock.patch.object(wc3_lutris, "detect_gpus", return_value=(False, "Intel", "NVIDIA")),
            mock.patch("builtins.input", side_effect=answers_ok),
            redirect_stdout(io.StringIO()),
        ):
            plan = wc3_lutris.prompt_interactive(args)
        self.assertIsNotNone(plan)
        assert plan is not None
        self.assertEqual(plan.lang, "en")
        self.assertEqual(plan.mode, "w3c-only")
        self.assertEqual(plan.base_dir, pathlib.Path("/tmp/wc3-test"))
        self.assertFalse(plan.download_installers)
        self.assertFalse(plan.run_installers)

        # 4) Ctrl+C cancels cleanly without raising KeyboardInterrupt
        with mock.patch("builtins.input", side_effect=KeyboardInterrupt), redirect_stdout(io.StringIO()):
            self.assertIsNone(wc3_lutris.prompt_interactive(args))


if __name__ == "__main__":
    unittest.main()
