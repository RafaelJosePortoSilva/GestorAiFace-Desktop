"""Caminhos de recursos e dados para os modos servidor e desktop.

No modo desktop (PyInstaller onefile) os arquivos do projeto são extraídos
para uma pasta temporária apagada a cada execução. Por isso a configuração,
o histórico e a biblioteca de firmware passam a viver na pasta do usuário.
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

APP_NAME = "GestorAiFace"
_MIGRATION_MARKER = ".migrado-v1"


def is_frozen() -> bool:
    """True quando executando dentro do .exe gerado pelo PyInstaller."""
    return bool(getattr(sys, "frozen", False))


def desktop_mode() -> bool:
    """True no .exe ou quando executado explicitamente em modo desktop."""
    if is_frozen():
        return True
    return os.getenv("WPS_DESKTOP_MODE", "").strip().lower() in {
        "1", "true", "yes", "on",
    }


def project_dir() -> Path:
    """Pasta do projeto no desenvolvimento."""
    return Path(__file__).resolve().parent.parent


def resource_path(relative: str) -> Path:
    """Resolve arquivos empacotados (static, ícone) nos dois modos."""
    if is_frozen():
        base = Path(getattr(sys, "_MEIPASS", "") or "")
        if base.is_dir():
            return base / relative
    return project_dir() / relative


def user_data_dir() -> Path:
    """Pasta gravável e persistente do aplicativo."""
    override = os.getenv("WPS_USER_DATA_DIR", "").strip()
    if override:
        return Path(override).expanduser()
    if sys.platform == "win32":
        root = os.getenv("APPDATA") or str(Path.home() / "AppData" / "Roaming")
        return Path(root) / APP_NAME
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / APP_NAME
    root = os.getenv("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(root) / APP_NAME


def _migration_roots() -> list[Path]:
    """Origens possíveis da instalação anterior (pasta do .exe e do projeto)."""
    roots: list[Path] = []
    if is_frozen():
        roots.append(Path(getattr(sys, "executable", "") or "").resolve().parent)
    roots.append(project_dir())
    unique: list[Path] = []
    seen: set[str] = set()
    for path in roots:
        key = str(path).lower()
        if key not in seen:
            seen.add(key)
            unique.append(path)
    return unique


def ensure_user_dirs() -> tuple[Path, Path]:
    """Cria as pastas de dados e migra a configuração antiga uma única vez.

    A migração procura ``config/`` e ``data/`` ao lado do executável (caso o
    .exe tenha sido colocado dentro do projeto) e na pasta do código-fonte.
    Arquivos já existentes na pasta do usuário nunca são sobrescritos.
    """
    root = user_data_dir()
    config_dir = root / "config"
    data_dir = root / "data"
    for path in (config_dir, data_dir, data_dir / "firmware"):
        path.mkdir(parents=True, exist_ok=True)

    marker = root / _MIGRATION_MARKER
    if not marker.exists():
        copied = False
        files = (
            "config/devices.json",
            "config/profiles.json",
            "data/history.jsonl",
            "data/firmware.json",
        )
        for legacy in _migration_roots():
            for relative in files:
                source = legacy / relative
                target = root / relative
                if source.is_file() and not target.exists():
                    target.parent.mkdir(parents=True, exist_ok=True)
                    try:
                        shutil.copy2(source, target)
                        copied = True
                    except OSError:
                        pass
            old_firmware = legacy / "data" / "firmware"
            if old_firmware.is_dir():
                for source in old_firmware.iterdir():
                    target = data_dir / "firmware" / source.name
                    if source.is_file() and not target.exists():
                        try:
                            shutil.copy2(source, target)
                            copied = True
                        except OSError:
                            pass
        if copied:
            marker.write_text("v1\n", encoding="utf-8")
    return config_dir, data_dir
