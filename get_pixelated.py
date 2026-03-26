"""Backward-compatible entrypoint for the original one-file workflow."""

from __future__ import annotations

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"

if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from pixelated_imgs.cli import main


if __name__ == "__main__":
    raise SystemExit(
        main(
            [
                "imgs",
                "--output-dir",
                "output",
                "--radius",
                "30",
                "--gap",
                "4",
            ]
        )
    )
