"""Entry point para desenvolvimento e para o PyInstaller.

Uso: .venv\\Scripts\\python.exe desktop_main.py
"""

from __future__ import annotations

import sys

from app.desktop import main

if __name__ == "__main__":
    sys.exit(main())
