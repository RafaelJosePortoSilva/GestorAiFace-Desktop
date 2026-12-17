"""Aplicativo desktop: servidor local embutido + janela nativa (WebView).

O servidor escuta apenas em 127.0.0.1 numa porta livre. Ao fechar a janela,
o processo e o servidor terminam juntos.
"""

from __future__ import annotations

import ctypes
import logging
import os
import socket
import subprocess
import sys
import threading
import time
from typing import Any, Callable

APP_TITLE = "Gestor de Relógios AiFace"
LOG = logging.getLogger("gestor.desktop")
_instance_mutex: Any = None


def _configure_logging() -> None:
    from app.paths import ensure_user_dirs, user_data_dir

    ensure_user_dirs()
    log_file = user_data_dir() / "desktop.log"
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[logging.FileHandler(log_file, encoding="utf-8")],
    )


def _acquire_single_instance() -> bool:
    """Impede duas instâncias do .exe ao mesmo tempo (somente Windows)."""
    global _instance_mutex
    if sys.platform != "win32":
        return False
    try:
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
        kernel32.CreateMutexW.restype = ctypes.c_void_p
        ctypes.set_last_error(0)  # CreateMutexW nao limpa o ultimo erro em caso de sucesso
        _instance_mutex = kernel32.CreateMutexW(
            None, False, "Local\\GestorAiFaceSingleInstance"
        )
        return ctypes.get_last_error() == 183  # ERROR_ALREADY_EXISTS
    except Exception:
        LOG.exception("Não foi possível verificar instância única; continuando")
        return False


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _start_local_server() -> tuple[Any, threading.Thread, int]:
    import uvicorn

    from app.main import app as fastapi_app

    port = _free_port()
    config = uvicorn.Config(
        fastapi_app,
        host="127.0.0.1",
        port=port,
        log_level="info",
        access_log=False,
        log_config=None,
    )
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, name="api-local", daemon=True)
    thread.start()

    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        if server.started:
            LOG.info("Servidor local pronto em http://127.0.0.1:%s", port)
            return server, thread, port
        if not thread.is_alive():
            raise RuntimeError("O servidor local encerrou durante a inicialização")
        time.sleep(0.05)
    raise RuntimeError("Tempo limite ao iniciar o servidor local")


def _open_data_folder() -> None:
    from app.paths import user_data_dir

    folder = str(user_data_dir())
    try:
        if sys.platform == "win32":
            os.startfile(folder)  # noqa: S606
        elif sys.platform == "darwin":
            subprocess.Popen(["open", folder])
        else:
            subprocess.Popen(["xdg-open", folder])
    except Exception:
        LOG.exception("Falha ao abrir a pasta de dados: %s", folder)


def _on_gui(window: Any, callback: Callable[[], Any]) -> None:
    """Executa uma ação na thread da interface (necessário para a bandeja)."""
    try:
        from webview.platforms import winforms

        view = winforms.BrowserView.instances.get(window.uid)
        if view is not None:
            view.Invoke(winforms.Func[winforms.Type](callback))
            return
    except Exception:
        LOG.debug("Execução via Invoke indisponível; chamando diretamente", exc_info=True)
    callback()


def _tray_image() -> Any:
    from PIL import Image, ImageDraw

    image = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.ellipse((3, 3, 61, 61), fill=(17, 24, 39, 255))
    draw.ellipse((10, 10, 54, 54), outline=(96, 165, 250, 255), width=4)
    draw.line((32, 32, 32, 17), fill=(255, 255, 255, 255), width=4)
    draw.line((32, 32, 44, 32), fill=(255, 255, 255, 255), width=4)
    return image


def _start_tray(window: Any) -> Any:
    """Cria o ícone na bandeja. Falhas não impedem o uso do aplicativo."""
    try:
        import pystray

        from app.paths import APP_NAME

        def open_window(icon: Any, item: Any) -> None:
            _on_gui(window, window.show)

        def quit_app(icon: Any, item: Any) -> None:
            icon.stop()
            _on_gui(window, window.destroy)

        icon = pystray.Icon(
            APP_NAME,
            _tray_image(),
            APP_TITLE,
            menu=pystray.Menu(
                pystray.MenuItem("Abrir janela", open_window, default=True),
                pystray.MenuItem("Abrir pasta de dados", lambda i, item: _open_data_folder()),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("Sair", quit_app),
            ),
        )
        threading.Thread(target=icon.run, name="bandeja", daemon=True).start()
        LOG.info("Ícone da bandeja criado")
        return icon
    except Exception:
        LOG.exception("Não foi possível criar o ícone da bandeja")
        return None


class _JsApi:
    """API exposta ao JavaScript da interface."""

    def __init__(self, get_window: Callable[[], Any]) -> None:
        self._get_window = get_window

    def quit(self) -> None:
        """Fecha o aplicativo (usado após preparar uma atualização)."""
        try:
            self._get_window().destroy()
        except Exception:
            LOG.exception("Falha ao fechar o aplicativo pela interface")


def _open_updates(window: Any) -> None:
    try:
        window.show()
        window.evaluate_js("switchSection('updates'); checkUpdates();")
    except Exception:
        LOG.exception("Falha ao abrir a aba de atualizações")


def _build_menu(get_window: Callable[[], Any]) -> list[Any]:
    from webview.menu import Menu, MenuAction, MenuSeparator

    return [
        Menu(
            "Arquivo",
            [
                MenuAction("Abrir pasta de dados", _open_data_folder),
                MenuSeparator(),
                MenuAction("Sair", lambda: get_window().destroy()),
            ],
        ),
        Menu(
            "Janela",
            [
                MenuAction("Minimizar para bandeja", lambda: get_window().hide()),
                MenuAction("Restaurar", lambda: get_window().show()),
            ],
        ),
        Menu(
            "Ajuda",
            [
                MenuAction(
                    "Verificar atualizações",
                    lambda: _open_updates(get_window()),
                ),
            ],
        ),
    ]


def main() -> int:
    _configure_logging()
    LOG.info("Iniciando %s", APP_TITLE)

    if _acquire_single_instance():
        LOG.info("Outra instância já está em execução")
        return 0

    # Modo desktop é sempre local: não exige token nem expõe a API na rede.
    os.environ.pop("WPS_API_TOKEN", None)
    os.environ.setdefault("WPS_DESKTOP_MODE", "1")

    try:
        server, server_thread, port = _start_local_server()
    except Exception:
        LOG.exception("Falha ao iniciar o servidor local")
        return 1

    icon = None
    try:
        import webview

        from app.paths import resource_path

        icon_file = resource_path("app/static/icon.ico")
        start_kwargs: dict[str, Any] = {}
        if icon_file.is_file():
            start_kwargs["icon"] = str(icon_file)

        window_ref: dict[str, Any] = {}
        window = webview.create_window(
            APP_TITLE,
            url=f"http://127.0.0.1:{port}/",
            width=1280,
            height=840,
            min_size=(980, 620),
            text_select=True,
            menu=_build_menu(lambda: window_ref["window"]),
            js_api=_JsApi(lambda: window_ref["window"]),
            minimized="--minimized" in sys.argv,
        )
        if window is None:
            raise RuntimeError("A janela principal não pôde ser criada")
        window_ref["window"] = window
        icon = _start_tray(window)
        webview.start(**start_kwargs)
    except Exception:
        LOG.exception("Erro na interface desktop")
    finally:
        if icon is not None:
            try:
                icon.stop()
            except Exception:
                LOG.debug("Falha ao encerrar a bandeja", exc_info=True)
        server.should_exit = True
        server_thread.join(timeout=5)
        LOG.info("Aplicativo encerrado")
    return 0
