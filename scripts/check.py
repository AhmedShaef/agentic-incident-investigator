"""Run local quality checks with the active project interpreter."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKS = (
    ("ruff", "format", "--check", "."),
    ("ruff", "check", "."),
    ("mypy", "src", "tests", "scripts"),
    ("pytest", "-v"),
)


def main() -> int:
    for command in CHECKS:
        print(f"\n> python -m {' '.join(command)}", flush=True)
        result = subprocess.run([sys.executable, "-m", *command], cwd=ROOT, check=False)
        if result.returncode:
            return result.returncode
    print("\nAll quality checks passed.", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
