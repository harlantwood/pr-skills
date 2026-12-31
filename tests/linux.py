"""`aos serve` and `aos link` use systemd, /proc and pidfd. macOS refuses them, so their tests need Linux."""

import sys
import unittest

needs_linux = unittest.skipIf(sys.platform == "darwin", "aos serve and aos link need Linux")
