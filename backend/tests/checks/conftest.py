from __future__ import annotations

from pathlib import Path
import sys

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[2]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

RULES_DIR = BACKEND_DIR / "pipeline" / "rules" / "definitions"


@pytest.fixture(scope="session")
def rules_dir() -> Path:
    return RULES_DIR
