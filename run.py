"""Lanzador para desarrollo y para PyInstaller."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

from monitor.__main__ import main

if __name__ == "__main__":
    main()
