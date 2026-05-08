"""
main.py — Entry point for AI Website Builder & Cloner
Run: python main.py
"""

import sys
import os

# Ensure the app directory is on the path so sibling modules resolve correctly
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# ── Dependency check ────────────────────────────────────────────
REQUIRED = {
    "customtkinter": "customtkinter",
    "requests":      "requests",
    "bs4":           "beautifulsoup4",
    "PIL":           "Pillow",
    "lxml":          "lxml",
}

missing = []
for module, pkg in REQUIRED.items():
    try:
        __import__(module)
    except ImportError:
        missing.append(pkg)

if missing:
    print("━" * 50)
    print("❌  Missing packages detected. Run:")
    print(f"    pip install {' '.join(missing)}")
    print("━" * 50)
    sys.exit(1)

# ── Launch GUI ──────────────────────────────────────────────────
from gui import App

def main() -> None:
    app = App()
    app.mainloop()

if __name__ == "__main__":
    main()
