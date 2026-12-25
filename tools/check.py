"""Run this before every push:  python3 tools/check.py     (Windows: py tools/check.py)

Copies the widget and its logos into the install page, then runs the tests.
The page serves its own copies, so without this step people would install an old version.
"""
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILES = ROOT / "site/files"


def copy(source, target):
    if not target.exists() or source.read_bytes() != target.read_bytes():
        shutil.copyfile(source, target)
        print("Updated", target.relative_to(ROOT).as_posix())


def main():
    copy(ROOT / "agent_dock.py", FILES / "agent_dock.txt")
    copy(ROOT / "dream.html", FILES / "dream.txt")
    logos = sorted((ROOT / "logos").glob("*.png"))
    for logo in logos:
        copy(logo, FILES / "logos" / logo.name)
    names = "".join(logo.stem + "\n" for logo in logos)
    if (FILES / "logos.txt").read_text("utf-8").split() != names.split():
        (FILES / "logos.txt").write_bytes(names.encode())
        print("Updated site/files/logos.txt")
    failed = subprocess.run([sys.executable, "-B", "-m", "unittest"], cwd=ROOT).returncode
    print("\nSomething failed. See above." if failed else "\nReady to commit.")
    return failed


if __name__ == "__main__":
    sys.exit(main())
