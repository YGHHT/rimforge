"""Frozen entry point for PyInstaller/Nuitka.

Uses absolute imports so the file works as a plain entry script; the
in-repo ``src/rimforge/cli.py`` keeps relative imports for the package.
"""

from rimforge.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
