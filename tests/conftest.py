from pathlib import Path
import pytest

from orbit.engine import OrbitEngine


@pytest.fixture
def workspace(tmp_path: Path):
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "python.md").write_text("Python programming uses functions and dictionaries.", encoding="utf-8")
    (docs / "robotics.txt").write_text("Robotics combines sensors, control systems, and programming.", encoding="utf-8")
    (docs / "ml.json").write_text('{"topic": "machine learning algorithms", "detail": "training data"}', encoding="utf-8")
    engine = OrbitEngine(tmp_path / "orbit.db")
    return tmp_path, docs, engine
