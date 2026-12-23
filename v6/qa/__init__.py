"""Independent package tests."""

import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "byd-poster-maker-v6"
sys.path.insert(0, str(SKILL))
