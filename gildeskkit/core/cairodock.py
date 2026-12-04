"""Controle do Cairo-Dock: arquivo de configuração, lançadores e início automático."""
from __future__ import annotations

import time
from pathlib import Path

import gi

gi.require_version("GLib", "2.0")
from gi.repository import GLib  # noqa: E402

from gildeskkit.core import paths  # noqa: E402
from gildeskkit.core.system import has_command, is_running, spawn_detached, stop_process  # noqa: E402

PROCESS = "cairo-dock"
AUTOSTART_NAME = "cairo-dock.desktop"

# Valores do menu "Visibilidade" do Cairo-Dock (ordem do cairo-dock.conf)
VISIBILITY = {
    "always-on-top": "0",
    "reserve-space": "1",
    "keep-below": "2",
    "hide-overlap-current": "3",
    "hide-overlap-any": "4",
    "always-hidden": "5",
    "shortcut": "6",
}


def installed() -> bool:
    return has_command(PROCESS)


def conf_path() -> Path:
    return paths.cairo_dock_theme_dir() / "cairo-dock.conf"


def launchers_dir() -> Path:
    return paths.cairo_dock_theme_dir() / "launchers"


def start(opengl: bool = True) -> None:
    if installed() and not is_running(PROCESS):
        spawn_detached([PROCESS, "-o" if opengl else "-c"])


def stop(wait: float = 3.0) -> None:
    stop_process(PROCESS)
    end = time.time() + wait
    while is_running(PROCESS) and time.time() < end:
        time.sleep(0.2)


def restart_if_running(opengl: bool = True) -> None:
    if is_running(PROCESS):
        stop()
        start(opengl)


def ensure_config(opengl: bool = True, timeout: float = 15.0) -> bool:
    """Garante que o Cairo-Dock já criou a configuração dele (1ª execução)."""
    if conf_path().exists():
        return True
    if not installed():
        return False
    was_running = is_running(PROCESS)
    start(opengl)
    end = time.time() + timeout
    while not conf_path().exists() and time.time() < end:
        time.sleep(0.5)
    time.sleep(1.0)  # deixa terminar de gravar
    if not was_running:
        stop()
    return conf_path().exists()


class ConfFile:
    """Edita o cairo-dock.conf preservando comentários (formato GKeyFile)."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or conf_path()
        self.kf = GLib.KeyFile()
        self.kf.load_from_file(str(self.path),
                               GLib.KeyFileFlags.KEEP_COMMENTS | GLib.KeyFileFlags.KEEP_TRANSLATIONS)

    def get(self, group: str, key: str) -> str | None:
        try:
            return self.kf.get_value(group, key)
        except GLib.Error:
            return None

    def set(self, group: str, key: str, value: str) -> None:
        self.kf.set_value(group, key, value)

    def remove(self, group: str, key: str) -> None:
        try:
            self.kf.remove_key(group, key)
        except GLib.Error:
            pass

    def save(self) -> None:
        self.kf.save_to_file(str(self.path))


# ---------- início automático ----------
def autostart_file() -> Path:
    return paths.autostart_dir() / AUTOSTART_NAME


def autostart_text(opengl: bool = True) -> str:
    flag = "-o" if opengl else "-c"
    return (
        "[Desktop Entry]\n"
        "Type=Application\n"
        f"Exec=cairo-dock {flag}\n"
        "Hidden=false\n"
        "NoDisplay=false\n"
        "X-GNOME-Autostart-enabled=true\n"
        "X-GNOME-Autostart-Delay=2\n"
        "Name=Cairo-Dock\n"
        "Comment=Dock 3D (criado pelo Gil Desk Kit)\n"
    )


def autostart_enabled() -> bool:
    f = autostart_file()
    if not f.exists():
        return False
    text = f.read_text(errors="ignore").lower()
    return "hidden=true" not in text and "x-gnome-autostart-enabled=false" not in text


# ---------- lançadores ----------
def launcher_origins() -> set[str]:
    out: set[str] = set()
    d = launchers_dir()
    if not d.is_dir():
        return out
    for f in d.glob("*.desktop"):
        for line in f.read_text(errors="ignore").splitlines():
            if line.startswith("Origin"):
                out.update(x.strip() for x in line.split("=", 1)[1].split(";") if x.strip())
    return out


def write_launcher(app_desktop: str, order: int) -> Path:
    d = launchers_dir()
    d.mkdir(parents=True, exist_ok=True)
    safe = app_desktop.replace("/", "_")
    f = d / f"gildeskkit-{order:02d}-{safe}"
    if not f.name.endswith(".desktop"):
        f = f.with_name(f.name + ".desktop")
    f.write_text(
        "[Desktop Entry]\n"
        "Container=_MainDock_\n"
        "Name=\nIcon=\nExec=\n"
        "prevent inhibate=false\n"
        "StartupWMClass=\n"
        "Terminal=false\n"
        "ShowOnViewport=0\n"
        f"Order={order}\n"
        "Icon Type=0\n"
        "Type=Application\n"
        f"Origin={app_desktop}\n"
    )
    return f
