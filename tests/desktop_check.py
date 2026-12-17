"""Verificação do modo desktop sem abrir a janela.

Uso: .venv\\Scripts\\python.exe tests\\desktop_check.py
Usa uma pasta temporária, sem alterar a configuração real nem os equipamentos.
"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path

import requests

PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT))

TEMP_DIR = Path(tempfile.mkdtemp(prefix="aiface-desktop-check-"))
os.environ["WPS_USER_DATA_DIR"] = str(TEMP_DIR)
os.environ["WPS_DESKTOP_MODE"] = "1"
os.environ.pop("WPS_CONFIG_DIR", None)
os.environ.pop("WPS_DATA_DIR", None)


def check(label: str, condition: bool) -> None:
    if not condition:
        raise AssertionError(label)
    print(f"PASS  {label}")


def main() -> int:
    from app import store
    from app.desktop import _start_local_server
    from app.paths import ensure_user_dirs

    config_dir, data_dir = ensure_user_dirs()
    check("pastas de dados criadas", config_dir.is_dir() and data_dir.is_dir())
    for relative in ("config/devices.json", "config/profiles.json", "data/history.jsonl"):
        if (PROJECT / relative).is_file():
            check(f"migração de {relative}", (TEMP_DIR / relative).is_file())
    check("store usa a pasta do usuário", store.CONFIG_DIR == config_dir)

    # Um arquivo já migrado não deve ser sobrescrito em uma nova execução.
    marker = config_dir / "devices.json"
    if marker.is_file():
        original = marker.read_text(encoding="utf-8")
        ensure_user_dirs()
        check("migração não sobrescreve", marker.read_text(encoding="utf-8") == original)

    server, thread, port = _start_local_server()
    try:
        base = f"http://127.0.0.1:{port}"
        meta = requests.get(base + "/api/meta", timeout=5).json()
        check("modo desktop na API", meta["desktop"] is True)
        check("token não exigido localmente", meta["auth_required"] is False)
        check("interface servida", requests.get(base + "/", timeout=5).status_code == 200)
        check("ícone servido", requests.get(base + "/icon.ico", timeout=5).status_code == 200)
        check("equipamentos servidos", isinstance(
            requests.get(base + "/api/devices", timeout=5).json(), list
        ))
        check("versão informada na API", bool(meta.get("version")))
        update = requests.get(base + "/api/update/check", timeout=30).json()
        check("consulta de atualização", update.get("current") == meta["version"]
              and "available" in update)
        denied = requests.post(base + "/api/update/install", json={}, timeout=5)
        check("instalação exige confirmação", denied.status_code == 400)
    finally:
        server.should_exit = True
        thread.join(timeout=5)

    shutil.rmtree(TEMP_DIR, ignore_errors=True)
    print("\nVerificação desktop concluída.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
