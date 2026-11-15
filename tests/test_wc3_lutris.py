import json
import pathlib
import sqlite3
import sys
import tempfile
import unittest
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
            self.assertNotIn("dxvk_version", w3c_yml)
            self.assertNotIn("vkd3d_version", w3c_yml)

            conn = sqlite3.connect(lutris_dir / "pga.db")
            slugs = sorted(r[0] for r in conn.execute("SELECT slug FROM games").fetchall())
            conn.close()
            self.assertEqual(slugs, ["battlenet-w3c-lutris", "w3champions-ge-lutris", "warcraft-iii-lutris"])

    def test_parse_sha256sums_and_certfix_guard(self) -> None:
        sums = wc3_lutris.parse_sha256sums("deadbeef  GE-Proton11-7-W3C.tar.gz\n")
        self.assertEqual(sums["GE-Proton11-7-W3C.tar.gz"], "deadbeef")

        with tempfile.TemporaryDirectory() as tmp:
            fake_dll = pathlib.Path(tmp) / "crypt32.dll"
            fake_dll.write_bytes(b"unexpected")
            res = wc3_lutris.apply_crypt32_certfix(fake_dll, dry_run=False)
            self.assertTrue(res.startswith("skipped_unexpected_sha256:"))


if __name__ == "__main__":
    unittest.main()
