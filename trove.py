#!/usr/bin/env python3
"""Entry point: python3 trove.py <command>. See src/cli.py for commands."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
