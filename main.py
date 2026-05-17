from pathlib import Path
import sys


def _bootstrap_local_site_packages() -> None:
    root = Path(__file__).resolve().parent
    for candidate in (root / ".deps", root / ".venv" / "Lib" / "site-packages"):
        if candidate.exists():
            sys.path.insert(0, str(candidate))


_bootstrap_local_site_packages()

from lightstudio.app import main


if __name__ == "__main__":
    main()
