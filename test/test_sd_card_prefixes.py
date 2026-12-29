"""Run with: python3 -m unittest discover test"""
import os
import sys
import tempfile
import unittest
from unittest import mock

# Paths are worked out from HOME at import, so point it at a scratch folder first
_HOME = tempfile.TemporaryDirectory()
os.environ["HOME"] = _HOME.name
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import ge_proton
import save_backup

USER = ge_proton._USER_DIR
SAVE = os.path.join("AppData", "Local", "Activision", "CoDWaW", "players", "save", "auto.svg")
PLUT = os.path.join("AppData", "Local", "Plutonium")


def write(prefix, rel, text):
    path = os.path.join(prefix, USER, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)


def read(prefix, rel):
    with open(os.path.join(prefix, USER, rel)) as f:
        return f.read()


class SdCardPrefixes(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.sd_root = os.path.join(tmp.name, "sd", "compatdata")
        self.nvme_root = os.path.join(tmp.name, "nvme", "compatdata")
        self.keep = os.path.join(tmp.name, "backup")
        os.makedirs(self.sd_root)
        os.makedirs(self.nvme_root)
        for target, name, value in (
            (ge_proton, "_SD_COMPATDATA", [self.sd_root]),
            (ge_proton, "_nvme_compatdata", lambda a: os.path.join(self.nvme_root, str(a))),
            (save_backup, "BACKUP_ROOT", self.keep),
        ):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.sd = os.path.join(self.sd_root, "10090")
        self.nvme = os.path.join(self.nvme_root, "10090")

    def make_nvme(self):
        os.makedirs(os.path.join(self.nvme, USER))

    def kept(self):
        return [os.path.join(d, f) for d, _, fs in os.walk(self.keep) for f in fs]

    def test_save_is_moved_and_the_card_links_to_it(self):
        self.make_nvme()
        write(self.sd, SAVE, "mission 5")
        ge_proton.retire_sd_card_prefixes(["10090"])
        self.assertEqual(read(self.nvme, SAVE), "mission 5")
        self.assertTrue(os.path.islink(self.sd))
        self.assertEqual(read(self.sd, SAVE), "mission 5")

    def test_second_run_changes_nothing(self):
        self.make_nvme()
        write(self.sd, SAVE, "mission 5")
        ge_proton.retire_sd_card_prefixes(["10090"])
        ge_proton.retire_sd_card_prefixes(["10090"])
        self.assertEqual(read(self.nvme, SAVE), "mission 5")
        self.assertEqual(self.kept(), [])

    def test_games_not_set_up_are_left_alone(self):
        self.make_nvme()
        other = os.path.join(self.sd_root, "42700")
        os.makedirs(os.path.join(self.nvme_root, "42700", USER))
        write(other, SAVE, "keep me")
        ge_proton.retire_sd_card_prefixes(["10090"])
        self.assertFalse(os.path.islink(other))
        self.assertEqual(read(other, SAVE), "keep me")

    def test_no_internal_prefix_keeps_the_card(self):
        write(self.sd, SAVE, "mission 5")
        ge_proton.retire_sd_card_prefixes(["10090"])
        self.assertFalse(os.path.islink(self.sd))
        self.assertEqual(read(self.sd, SAVE), "mission 5")

    def test_different_save_is_kept_not_overwritten(self):
        write(self.nvme, SAVE, "internal")
        write(self.sd, SAVE, "card")
        ge_proton.retire_sd_card_prefixes(["10090"])
        self.assertEqual(read(self.nvme, SAVE), "internal")
        self.assertEqual(len(self.kept()), 1)
        with open(self.kept()[0]) as f:
            self.assertEqual(f.read(), "card")

    def test_failed_copy_keeps_the_card(self):
        self.make_nvme()
        write(self.sd, SAVE, "mission 5")
        with mock.patch.object(ge_proton.shutil, "copy2", side_effect=OSError(28, "No space left")):
            ge_proton.retire_sd_card_prefixes(["10090"])
        self.assertFalse(os.path.islink(self.sd))
        self.assertEqual(read(self.sd, SAVE), "mission 5")
        self.assertFalse(os.path.exists(os.path.join(self.nvme, USER, SAVE)))

    @unittest.skipIf(os.geteuid() == 0, "root can read everything")
    def test_unreadable_folder_keeps_the_card(self):
        self.make_nvme()
        write(self.sd, SAVE, "mission 5")
        locked = os.path.join(self.sd, USER, os.path.dirname(SAVE))
        os.chmod(locked, 0)
        self.addCleanup(os.chmod, locked, 0o700)
        ge_proton.retire_sd_card_prefixes(["10090"])
        os.chmod(locked, 0o700)
        self.assertFalse(os.path.islink(self.sd))
        self.assertEqual(read(self.sd, SAVE), "mission 5")

    def test_card_already_linked_to_internal(self):
        write(self.nvme, SAVE, "mission 5")
        os.rmdir(self.sd_root)
        os.symlink(self.nvme_root, self.sd_root)
        ge_proton.retire_sd_card_prefixes(["10090"])
        self.assertFalse(os.path.islink(self.nvme))
        self.assertEqual(read(self.nvme, SAVE), "mission 5")

    def test_plutonium_moves_stats_but_not_its_own_files(self):
        self.make_nvme()
        stats = os.path.join(PLUT, "storage", "t4", "players", "mpdata")
        write(self.sd, stats, "rank 55")
        for rel in (("bin", "plutonium.exe"), ("storage", "t4", "zone", "a.ff")):
            write(self.sd, os.path.join(PLUT, *rel), "x")
        write(self.sd, os.path.join("AppData", "Local", "Temp", "junk"), "x")
        ge_proton.retire_sd_card_prefixes(["10090"])
        self.assertEqual(read(self.nvme, stats), "rank 55")
        found = [f for _, _, fs in os.walk(self.nvme) for f in fs]
        self.assertEqual(found, ["mpdata"])


if __name__ == "__main__":
    unittest.main()
