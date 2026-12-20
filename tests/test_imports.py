import sys
from pathlib import Path


def test_package_imports():
    import studio.core
    import studio.economy

    assert studio.core.__name__ == "studio.core"
    assert studio.economy.__name__ == "studio.economy"


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    test_package_imports()
    print("PASS: studio.core and studio.economy")
