# -*- coding: utf-8 -*-
"""noca_windows_preflight.py の単体テスト。"""

from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

import noca_windows_preflight as preflight  # noqa: E402


class TestNocaWindowsPreflight(unittest.TestCase):
    """ReadOnly 3 点診断ロジックの検証。"""

    def test_ownership_labels_ok(self) -> None:
        result = preflight.evaluate_ownership_labels(
            {
                preflight.LABEL_MANAGED_BY: "noca-cli",
                preflight.LABEL_INSTALLATION_ID: "inst-demo-001",
            }
        )
        self.assertEqual(result["state"], "ok")
        self.assertEqual(result["missing_keys"], [])

    def test_ownership_labels_detects_missing_and_short_key(self) -> None:
        result = preflight.evaluate_ownership_labels({"managed_by": "noca-cli"})
        self.assertEqual(result["state"], "missing")
        self.assertIn(preflight.LABEL_MANAGED_BY, result["missing_keys"])
        self.assertIn(preflight.LABEL_INSTALLATION_ID, result["missing_keys"])
        self.assertIn("managed_by", result["short_key_drift"])

    def test_monitor_single_under_limit(self) -> None:
        res = preflight.evaluate_monitors([{"left": 0, "top": 0, "right": 1920, "bottom": 1080}])
        self.assertEqual(res["state"], "ok")
        self.assertFalse(res["requires_display_root"])
        self.assertEqual(res["monitor_count"], 1)

    def test_monitor_dual_triggers_display_root_warning(self) -> None:
        res = preflight.evaluate_monitors(
            [
                {"left": 0, "top": 0, "right": 3440, "bottom": 1440},
                {"left": 3440, "top": 0, "right": 5360, "bottom": 1080},
            ]
        )
        self.assertEqual(res["state"], "warning")
        self.assertTrue(res["requires_display_root"])
        self.assertEqual(res["virtual_width"], 5360)

    def test_monitor_empty_returns_unknown(self) -> None:
        res = preflight.evaluate_monitors([])
        self.assertEqual(res["state"], "unknown")

    def test_env_live_docker_down(self) -> None:
        def fake_runner(_cmd: list[str]) -> tuple[int, str]:
            return 1, "cannot connect to docker daemon"

        res = preflight.check_environment_live(runner=fake_runner)
        self.assertEqual(res["state"], "error")
        self.assertFalse(res["docker_running"])

    def test_env_live_all_ok(self) -> None:
        def fake_runner(cmd: list[str]) -> tuple[int, str]:
            joined = " ".join(cmd)
            if "docker info" in joined:
                return 0, "27.0.0"
            if "noca sandbox info" in joined:
                return 0, "STATE: running"
            if "docker inspect" in joined:
                payload = {
                    preflight.LABEL_MANAGED_BY: "noca-cli",
                    preflight.LABEL_INSTALLATION_ID: "inst-demo-123",
                }
                return 0, json.dumps(payload)
            return 1, "unexpected"

        res = preflight.check_environment_live(runner=fake_runner)
        self.assertEqual(res["state"], "ok")
        self.assertEqual(res["ownership"]["state"], "ok")

    def test_cli_demo_json_output(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(ROOT_DIR / "noca_windows_preflight.py"), "--demo", "--json"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr)
        data = json.loads(proc.stdout)
        self.assertTrue(data["readonly"])
        self.assertEqual(set(data["checks"].keys()), {"env", "cursor", "monitor"})

    def test_cli_demo_text_contains_links(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(ROOT_DIR / "noca_windows_preflight.py"), "--demo"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr)
        self.assertIn(preflight.ZENN_ARTICLE_URL, proc.stdout)
        self.assertIn(preflight.ZENN_BOOK_URL, proc.stdout)
        self.assertIn(preflight.BOOTH_SHOP_URL, proc.stdout)


if __name__ == "__main__":
    unittest.main()
