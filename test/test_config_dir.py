"""Run with: python3 -m unittest discover test"""
import os
import re
import sys
import unittest
from unittest import mock

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "src"))

import config

CONFIGS = os.path.join(ROOT, "assets", "configs")


def config_dir(model, resolution):
    with mock.patch.object(config, "load", lambda: {"deck_model": model, "other_device": resolution}):
        return config.get_model_config_dir()


class ConfigDir(unittest.TestCase):
    def test_every_resolution_in_setup_has_configs(self):
        with open(os.path.join(ROOT, "src", "ui_setup.py")) as f:
            picks = set(re.findall(r'\("(\d+x\d+)", "\d+ x \d+"\)', f.read()))
        self.assertEqual(len(picks), 4)
        for model in ("other", "steam_machine"):
            for pick in picks:
                with self.subTest(model=model, pick=pick):
                    path = os.path.join(CONFIGS, config_dir(model, pick), "MW1", "iw3sp_mod_config.cfg")
                    with open(path) as f:
                        self.assertIn(f'seta r_mode "{pick}"', f.read())

    def test_own_resolution_still_gets_configs(self):
        self.assertTrue(os.path.isdir(os.path.join(CONFIGS, config_dir("other", "own"))))

    def test_other_devices_are_not_affected(self):
        self.assertEqual(config_dir("lcd", None), "LCD")
        self.assertEqual(config_dir("oled", None), "OLED")
        self.assertEqual(config_dir("other", "1920x1200_144hz"), "Other/1920x1200_144hz")


if __name__ == "__main__":
    unittest.main()
