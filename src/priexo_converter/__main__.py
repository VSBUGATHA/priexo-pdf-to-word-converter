"""Entry point for running `python -m priexo_converter` or frozen executable."""

from __future__ import annotations

import multiprocessing
import sys
from pathlib import Path

# Support PyInstaller direct script execution as well as module execution
if __package__ in (None, ""):
    src_dir = Path(__file__).resolve().parent.parent
    if str(src_dir) not in sys.path:
        sys.path.insert(0, str(src_dir))
    from priexo_converter.app import main
else:
    from .app import main


if __name__ == "__main__":
    multiprocessing.freeze_support()
    sys.exit(main())
