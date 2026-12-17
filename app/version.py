"""Versão do aplicativo e repositório usado pelo atualizador."""

from __future__ import annotations

import os

__version__ = "1.1.0"

# Sobrescreva com WPS_GITHUB_REPO para usar outro repositório (owner/repo).
GITHUB_REPO = os.getenv("WPS_GITHUB_REPO", "RafaelJosePortoSilva/GestorAiFace-Desktop").strip()
