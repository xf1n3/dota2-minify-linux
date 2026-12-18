"""dota2-minify-linux: a Dota 2 mod patcher & toolkit rebuilt for Arch Linux.

The package directory is added to ``sys.path`` so the modules mirror the
classic Minify layout (``core``, ``patch``, ``ui``, ``plugins``, ``helper``,
``conditions``) that community mods and plugins import.
"""

import os
import sys

__version__ = "2.0.2"

_PACKAGE_DIR = os.path.dirname(os.path.abspath(__file__))
if _PACKAGE_DIR not in sys.path:
    sys.path.insert(0, _PACKAGE_DIR)
