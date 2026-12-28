"""The macOS sources for process, mount and packet facts."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from aos.adapters.harness import ancestors
from aos.core import claims, location


@unittest.skipUnless(sys.platform == "darwin", "Needs macOS")
class Darwin(unittest.TestCase):
    def setUp(self):
        from aos.core import darwin

        self.darwin = darwin

    def test_struct_sizes_match_the_headers(self):
        import ctypes

        self.assertEqual(ctypes.sizeof(self.darwin.Process), 136)
        self.assertEqual(ctypes.sizeof(self.darwin.Mount), 2168)

    def test_boot_is_stable_across_processes(self):
        other = subprocess.check_output([sys.executable, "-c", "from aos.core.claims import BOOT; print(BOOT)"], text=True)
        self.assertRegex(claims.BOOT, r"\A[0-9A-F-]{36}\Z")
        self.assertEqual(other.strip(), claims.BOOT)

    def test_exit_and_a_reused_pid_prove_death(self):
        self.assertFalse(claims.gone(claims.identity()))
        self.assertTrue(claims.gone(claims.identity().rsplit("/", 1)[0] + "/0"))
        child = subprocess.Popen(["/bin/sleep", "30"])
        sender = claims.identity(child.pid)
        self.assertFalse(claims.gone(sender))
        child.kill()
        child.wait()
        self.assertTrue(claims.gone(sender))

    def test_ancestors_match_ps(self):
        chain = list(ancestors(os.getpid()))
        self.assertGreater(len(chain), 1)
        parents = {pid: above for (pid, _, _), (above, _, _) in zip(chain, chain[1:])}
        for pid, above in parents.items():
            self.assertEqual(int(subprocess.check_output(["ps", "-o", "ppid=", "-p", str(pid)])), above)

    def test_name_follows_argv(self):
        """Claude Code runs from a file named by version, with `claude` as argv[0]."""
        child = subprocess.Popen(["claude", "30"], executable="/bin/sleep")
        self.addCleanup(child.wait)
        self.addCleanup(child.kill)
        self.assertEqual(self.darwin.parent(child.pid), ("claude", os.getpid()))

    def test_home_is_on_a_local_filesystem(self):
        table = location.mounts()
        self.assertIn(Path("/"), table)
        with tempfile.TemporaryDirectory() as folder:
            location.check(Path(folder).resolve(), table, directory=True)

    def test_allocation_reserves_blocks(self):
        with tempfile.TemporaryFile() as file:
            location.allocate(file.fileno(), 1 << 20)
            self.assertEqual(os.fstat(file.fileno()).st_size, 1 << 20)
            self.assertGreaterEqual(os.fstat(file.fileno()).st_blocks * 512, 1 << 20)

    def test_packets_keep_boundaries_and_end(self):
        from aos.observe.store import receive

        parent, child = self.darwin.packets()
        big = b"x" * (900 << 10)
        with child:
            parent.setblocking(False)
            parent.send(b"one")
            parent.send(big)
            parent.close()
            self.assertEqual([receive(child), receive(child), receive(child)], [b"one", big, b""])
