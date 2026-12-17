#!/usr/bin/env python3
"""ProvenAim entry point: python3 provenaim.py <command> ..."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from provenaim.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
