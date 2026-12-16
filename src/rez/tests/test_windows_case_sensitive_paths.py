# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the Rez Project


"""
Test that paths found on Windows keep their case, so they also work on
case-sensitive drives (e.g. an NFS export mounted on a Windows client with
casesensitive=yes).

On Windows, ``os.path.normcase`` lowercases paths. These tests make it do the
same on any OS, so that they run on the (case-sensitive) file systems used by
CI on Linux and macOS, which is exactly the situation of a case-sensitive
drive on Windows.
"""
import os
import shutil
import tempfile
import types
import unittest
import unittest.mock

from rez import plugin_managers
from rez.tests.util import TestBase
from rez.utils import which as which_module


def _windows_normcase(path: str) -> str:
    """What ``os.path.normcase`` does on Windows."""
    return path.lower().replace("/", "\\") if os.sep == "\\" else path.lower()


class TestWindowsCaseSensitivePaths(TestBase):
    def setUp(self) -> None:
        TestBase.setUp(self)
        self.root = tempfile.mkdtemp(prefix="rez_case_sensitive_")
        self.addCleanup(shutil.rmtree, self.root)

        patcher = unittest.mock.patch("os.path.normcase", side_effect=_windows_normcase)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_which_keeps_case(self) -> None:
        """which() finds an executable in a folder with capitals in its name."""
        scripts_dir = os.path.join(self.root, "Scripts")
        os.makedirs(scripts_dir)
        executable = os.path.join(scripts_dir, "python.exe")
        with open(executable, "w"):
            pass
        os.chmod(executable, 0o755)

        env = {
            "PATH": scripts_dir,
            "PATHEXT": os.pathsep.join([".COM", ".EXE", ".BAT"]),
        }
        with unittest.mock.patch.object(
            which_module, "sys", types.SimpleNamespace(platform="win32")
        ):
            found = which_module.which("python", env=env)

        self.assertEqual(found, executable)

    def test_which_searches_folders_differing_by_case_once(self) -> None:
        """Folders that only differ by case are still treated as one."""
        scripts_dir = os.path.join(self.root, "Scripts")
        os.makedirs(scripts_dir)

        searched = []
        real_join = os.path.join

        def recording_join(*parts):
            searched.append(parts[0])
            return real_join(*parts)

        env = {
            "PATH": os.pathsep.join([scripts_dir, scripts_dir.upper()]),
            "PATHEXT": ".EXE",
        }
        with unittest.mock.patch.object(
            which_module, "sys", types.SimpleNamespace(platform="win32")
        ), unittest.mock.patch("os.path.join", side_effect=recording_join):
            which_module.which("python", env=env)

        self.assertNotIn(scripts_dir.upper(), searched)

    def test_plugin_path_keeps_case(self) -> None:
        """extend_path() finds plugins under a folder with capitals in its name."""
        site_packages = os.path.join(self.root, "Lib", "site-packages")
        plugin_dir = os.path.join(site_packages, "rezplugins", "shell")
        os.makedirs(plugin_dir)
        with open(os.path.join(plugin_dir, "__init__.py"), "w"):
            pass

        fake_config = types.SimpleNamespace(
            plugin_path=[site_packages],
            debug=lambda name: False,
        )
        # The same folder again, which must not be added twice.
        fake_plugin_manager = types.SimpleNamespace(
            rezplugins_module_paths=[site_packages],
        )
        with unittest.mock.patch.object(plugin_managers, "config", fake_config), \
                unittest.mock.patch.object(plugin_managers, "plugin_manager", fake_plugin_manager):
            path = plugin_managers.extend_path([], "rezplugins.shell")

        self.assertEqual(path, [plugin_dir])


if __name__ == '__main__':
    unittest.main()
