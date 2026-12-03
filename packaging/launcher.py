"""Launcher for the PyInstaller build.

PyInstaller bundles the script given to Analysis as a top-level module,
so fares_deck/main.py cannot be used directly: its relative imports
(`from . import ...`) fail with "attempted relative import with no known
parent package". This launcher imports the package properly, so the whole
fares_deck package is bundled as a package and its relative imports work.
"""

from fares_deck.main import main

if __name__ == "__main__":
    main()
