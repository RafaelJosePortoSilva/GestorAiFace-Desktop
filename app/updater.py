"""Atualização do aplicativo via GitHub Releases.

Fluxo:

1. ``check()`` consulta a release mais recente e compara com a versão atual;
2. ``stage_install()`` baixa o ``.exe``, valida o SHA256 (quando publicado) e
   grava um script que substitui o executável assim que o aplicativo sair;
3. a interface chama ``pywebview.api.quit()`` e o script reinicia o app.

Nada é escrito na pasta temporária do PyInstaller: os arquivos ficam em
``%APPDATA%\\GestorAiFace\\updates\\`` (ou ``WPS_USER_DATA_DIR``).
"""

from __future__ import annotations

import hashlib
import logging
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import requests

from .paths import is_frozen, user_data_dir
from .version import GITHUB_REPO, __version__

LOG = logging.getLogger("gestor.updater")

API_URL = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
RELEASES_URL = f"https://github.com/{GITHUB_REPO}/releases"
REQUEST_TIMEOUT = (5, 15)
MAX_DOWNLOAD = 300 * 1024 * 1024  # 300 MB
CHUNK_SIZE = 1024 * 1024

_INSTALL_SCRIPT = r"""param(
  [Parameter(Mandatory=$true)][string]$Target,
  [Parameter(Mandatory=$true)][string]$NewExe,
  [string]$Pids = '',
  [switch]$Minimized,
  [string]$LogFile = ''
)

$ErrorActionPreference = 'Stop'

function Write-Log($text) {
  if ($LogFile) { Add-Content -LiteralPath $LogFile -Value ("$(Get-Date -Format s) updater: $text") -ErrorAction SilentlyContinue }
}

try {
  $deadline = (Get-Date).AddSeconds(120)

  # Espera o aplicativo antigo liberar o executável. No modo onefile existem
  # dois processos: o bootloader e o processo filho que abre a janela.
  foreach ($entry in ($Pids -split ',')) {
    $pidValue = 0
    if (-not [int]::TryParse($entry, [ref]$pidValue) -or $pidValue -le 0) { continue }
    while (Get-Process -Id $pidValue -ErrorAction SilentlyContinue) {
      if ((Get-Date) -ge $deadline) { throw "Tempo limite esperando o processo $pidValue encerrar" }
      Start-Sleep -Milliseconds 300
    }
  }

  Start-Sleep -Milliseconds 700

  if (-not (Test-Path -LiteralPath $NewExe -PathType Leaf)) { throw "Arquivo atualizado não encontrado: $NewExe" }

  $backup = "$Target.old"
  Remove-Item -LiteralPath $backup -Force -ErrorAction SilentlyContinue
  Move-Item -LiteralPath $Target -Destination $backup -Force
  try {
    Move-Item -LiteralPath $NewExe -Destination $Target -Force
  } catch {
    if (Test-Path -LiteralPath $backup -PathType Leaf) { Move-Item -LiteralPath $backup -Destination $Target -Force }
    throw
  }

  Remove-Item -LiteralPath $backup -Force -ErrorAction SilentlyContinue
  Write-Log "executavel substituido: $Target"

  if ($Minimized) { Start-Process -FilePath $Target -ArgumentList '--minimized' }
  else { Start-Process -FilePath $Target }
  Write-Log "aplicativo reiniciado"
} catch {
  Write-Log "falha: $($_.Exception.Message)"
}
"""


def _headers() -> dict[str, str]:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "GestorAiFace-Updater",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    token = os.getenv("WPS_GITHUB_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def version_tuple(value: str) -> tuple[int, ...]:
    """Converte ``v1.2.3`` ou ``1.2`` em uma tupla comparável."""
    numbers = [int(part) for part in re.findall(r"\d+", value or "")]
    return tuple(numbers[:4])


def _is_newer(candidate: str, current: str) -> bool:
    a, b = version_tuple(candidate), version_tuple(current)
    size = max(len(a), len(b))
    return a + (0,) * (size - len(a)) > b + (0,) * (size - len(b))


def check() -> dict[str, Any]:
    """Retorna os dados da última release, sem modificar nada no computador."""
    result: dict[str, Any] = {
        "current": __version__,
        "latest": None,
        "available": False,
        "release_name": "",
        "published_at": "",
        "notes": "",
        "asset": None,
        "size": None,
        "download_url": None,
        "sha256_url": None,
        "url": RELEASES_URL,
        "error": None,
    }
    try:
        response = requests.get(API_URL, headers=_headers(), timeout=REQUEST_TIMEOUT)
        if response.status_code == 404:
            result["error"] = "Nenhuma release publicada ainda."
            return result
        if response.status_code == 403:
            result["error"] = (
                "Limite da API do GitHub atingido. Tente novamente mais tarde ou "
                "defina WPS_GITHUB_TOKEN."
            )
            return result
        response.raise_for_status()
        release = response.json()

        tag = str(release.get("tag_name") or "").strip()
        latest = tag.lstrip("vV") if tag else ""
        assets = release.get("assets") or []
        exe_asset = next(
            (
                item for item in assets
                if str(item.get("name", "")).lower().endswith(".exe")
                and not str(item.get("name", "")).lower().endswith(".sha256")
            ),
            None,
        )
        sha_asset = None
        if exe_asset:
            exe_name = str(exe_asset.get("name", "")).lower()
            sha_asset = next(
                (
                    item for item in assets
                    if str(item.get("name", "")).lower().startswith(exe_name)
                    and str(item.get("name", "")).lower().endswith(".sha256")
                ),
                None,
            )

        result.update({
            "latest": latest or None,
            "available": bool(latest and exe_asset and _is_newer(latest, __version__)),
            "release_name": str(release.get("name") or tag or ""),
            "published_at": str(release.get("published_at") or ""),
            "notes": str(release.get("body") or ""),
            "asset": exe_asset.get("name") if exe_asset else None,
            "size": exe_asset.get("size") if exe_asset else None,
            "download_url": exe_asset.get("browser_download_url") if exe_asset else None,
            "sha256_url": sha_asset.get("browser_download_url") if sha_asset else None,
            "url": str(release.get("html_url") or RELEASES_URL),
        })
        if not exe_asset:
            result["error"] = "A release não contém um arquivo .exe para download."
        LOG.info(
            "Verificação de atualização: atual=%s release=%s disponível=%s",
            __version__, latest or "—", result["available"],
        )
    except requests.RequestException as exc:
        result["error"] = f"Não foi possível consultar o GitHub: {exc}"
        LOG.warning("Falha ao verificar atualização: %s", exc)
    return result


def _download(url: str, target: Path) -> None:
    with requests.get(
        url, headers={**_headers(), "Accept": "application/octet-stream"},
        timeout=REQUEST_TIMEOUT, stream=True,
    ) as response:
        response.raise_for_status()
        total = int(response.headers.get("Content-Length") or 0)
        if total > MAX_DOWNLOAD:
            raise RuntimeError("O arquivo de atualização excede o limite de 300 MB.")
        written = 0
        with target.open("wb") as handle:
            for chunk in response.iter_content(chunk_size=CHUNK_SIZE):
                if not chunk:
                    continue
                written += len(chunk)
                if written > MAX_DOWNLOAD:
                    raise RuntimeError("O arquivo de atualização excede o limite de 300 MB.")
                handle.write(chunk)
        if written == 0:
            raise RuntimeError("O download da atualização veio vazio.")


def _expected_sha256(info: dict[str, Any]) -> str | None:
    url = info.get("sha256_url")
    if not url:
        return None
    try:
        response = requests.get(url, headers=_headers(), timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        text = response.text.strip()
    except requests.RequestException as exc:
        LOG.warning("Não foi possível ler o SHA256 da release: %s", exc)
        return None
    match = re.search(r"\b([0-9a-fA-F]{64})\b", text)
    return match.group(1).lower() if match else None


def stage_install(info: dict[str, Any]) -> dict[str, Any]:
    """Baixa e prepara a atualização. O app deve ser fechado logo depois."""
    if sys.platform != "win32":
        raise RuntimeError("A instalação automática está disponível apenas no Windows.")
    if not is_frozen():
        raise RuntimeError("A instalação automática só funciona no executável (.exe).")
    if not info.get("available"):
        raise RuntimeError("Não há uma versão mais recente para instalar.")
    if not info.get("asset"):
        raise RuntimeError("A release não oferece um arquivo .exe.")

    update_dir = user_data_dir() / "updates"
    update_dir.mkdir(parents=True, exist_ok=True)
    download_url = info.get("download_url")
    if not download_url:
        raise RuntimeError("Link de download indisponível na release.")

    partial = update_dir / "GestorAiFace_new.exe.part"
    staged = update_dir / "GestorAiFace_new.exe"
    for stale in (partial, staged, update_dir / "install_update.ps1"):
        if stale.exists():
            try:
                stale.unlink()
            except OSError:
                pass

    LOG.info("Baixando atualização %s", info.get("latest"))
    _download(download_url, partial)

    expected = _expected_sha256(info)
    if expected:
        digest = hashlib.sha256()
        with partial.open("rb") as handle:
            for chunk in iter(lambda: handle.read(CHUNK_SIZE), b""):
                digest.update(chunk)
        actual = digest.hexdigest()
        if actual != expected:
            partial.unlink(missing_ok=True)
            raise RuntimeError(
                f"Falha na verificação SHA256 (esperado {expected[:12]}…, obtido {actual[:12]}…)."
            )
        LOG.info("SHA256 conferido: %s", actual[:12])

    partial.replace(staged)

    target = Path(sys.executable).resolve()
    script = update_dir / "install_update.ps1"
    script.write_text(_INSTALL_SCRIPT, encoding="utf-8")

    pids = [os.getpid(), os.getppid()]
    unique_pids = ",".join(str(pid) for pid in dict.fromkeys(p for p in pids if p > 0))
    log_file = user_data_dir() / "desktop.log"
    args = [
        "powershell", "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden",
        "-ExecutionPolicy", "Bypass", "-File", str(script),
        "-Target", str(target),
        "-NewExe", str(staged),
        "-Pids", unique_pids,
        "-LogFile", str(log_file),
    ]
    if "--minimized" in sys.argv:
        args.append("-Minimized")

    creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    subprocess.Popen(args, creationflags=creation_flags)
    LOG.info("Atualização preparada; aguardando o encerramento do aplicativo")
    return {
        "started": True,
        "version": info.get("latest"),
        "size": staged.stat().st_size,
        "message": "Atualização baixada. O aplicativo será fechado e reiniciado automaticamente.",
    }
