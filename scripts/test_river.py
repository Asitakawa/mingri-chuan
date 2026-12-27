"""Check local preview boundaries without binding any external interface."""
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import river


class PreviewTests(TestCase):
    def test_host_allowlist(self):
        with patch.object(river, "free_port") as port:
            for address in ["0.0.0.0", "127.0.0.1", "::1", "localhost", "8.8.8.8",
                            "169.254.1.10", "172.15.2.1", "172.32.1.1", "192.168.1.1:3210"]:
                with self.subTest(address=address), self.assertRaises(SystemExit):
                    river.lan_address(address)
            port.assert_not_called()
            for address in ["10.1.2.3", "172.16.0.1", "172.31.253.1", "192.168.5.12"]:
                self.assertEqual(river.lan_address(address), address)
                port.assert_called_with(0, address)

    def test_non_local_host_is_refused(self):
        with patch.object(river, "free_port", side_effect=OSError("Cannot assign requested address")):
            with self.assertRaises(SystemExit):
                river.lan_address("192.168.0.1")

    def test_build_does_not_change_a_live_preview(self):
        with TemporaryDirectory() as root:
            project = Path(root)
            (project / ".local").mkdir()
            web = project / "web"
            output = web / ".output"
            output.mkdir(parents=True)
            source = output / "asset.js"
            source.write_text("first")
            with patch.object(river, "ROOT", project), patch.object(river, "WEB", web), ExitStack() as stack:
                self.assertEqual(river.frontend_output(stack, False), output)
                copy = river.frontend_output(stack, True)
                source.write_text("second")
                self.assertEqual((copy / "asset.js").read_text(), "first")
            self.assertFalse(copy.exists())
            self.assertEqual(source.read_text(), "second")
