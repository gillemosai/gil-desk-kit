"""Informações do sistema e utilitários (comandos, processos, extensões)."""
from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

from gildeskkit.core.backend import Backend


def has_command(cmd: str) -> bool:
    return shutil.which(cmd) is not None


def session_type() -> str:
    """'x11', 'wayland' ou 'desconhecida'."""
    return (os.environ.get("XDG_SESSION_TYPE") or "desconhecida").lower()


def desktop() -> str:
    return os.environ.get("XDG_CURRENT_DESKTOP", "")


def is_gnome() -> bool:
    return "gnome" in desktop().lower() or "zorin" in desktop().lower()


def distro() -> dict[str, str]:
    info: dict[str, str] = {}
    try:
        for line in Path("/etc/os-release").read_text().splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                info[k] = v.strip().strip('"')
    except OSError:
        pass
    return info


def gnome_shell_version() -> str:
    if not has_command("gnome-shell"):
        return ""
    out = subprocess.run(["gnome-shell", "--version"], capture_output=True, text=True)
    return out.stdout.strip().replace("GNOME Shell ", "")


def package_manager() -> str:
    for pm in ("apt-get", "dnf", "pacman", "zypper"):
        if has_command(pm):
            return pm
    return ""


INSTALL_HINT = {
    "apt-get": "sudo apt install {pkg}",
    "dnf": "sudo dnf install {pkg}",
    "pacman": "sudo pacman -S {pkg}",
    "zypper": "sudo zypper install {pkg}",
}


def install_hint(pkg: str) -> str:
    tpl = INSTALL_HINT.get(package_manager(), "instale o pacote {pkg}")
    return tpl.format(pkg=pkg)


# ---------- processos ----------
def is_running(name: str) -> bool:
    if not has_command("pgrep"):
        return False
    return subprocess.run(["pgrep", "-x", name], capture_output=True).returncode == 0


def stop_process(name: str) -> None:
    if has_command("pkill"):
        subprocess.run(["pkill", "-x", name], capture_output=True)


def spawn_detached(argv: list[str]) -> None:
    subprocess.Popen(argv, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     stdin=subprocess.DEVNULL, start_new_session=True)


def monitor_count() -> int:
    """Quantos monitores estão ligados (1 se não der para saber)."""
    if has_command("xrandr"):
        out = subprocess.run(["xrandr", "--listmonitors"], capture_output=True, text=True)
        m = re.match(r"\s*Monitors:\s*(\d+)", out.stdout)
        if m and int(m.group(1)) > 0:
            return int(m.group(1))
    try:
        import gi
        gi.require_version("Gdk", "4.0")
        from gi.repository import Gdk
        display = Gdk.Display.get_default()
        if display:
            return max(1, display.get_monitors().get_n_items())
    except Exception:
        pass
    return 1


# ---------- extensões do GNOME Shell ----------
SHELL = "org.gnome.shell"


class Extensions:
    """Liga/desliga extensões editando as listas do GSettings.

    Funciona mesmo sem o comando `gnome-extensions` e é lido pelo Shell em tempo real.
    """

    def __init__(self, backend: Backend) -> None:
        self.b = backend

    def available(self) -> bool:
        return self.b.schema_exists(SHELL)

    def enabled(self) -> list[str]:
        return self.b.get_strv(SHELL, "enabled-extensions") if self.available() else []

    def is_enabled(self, uuid: str) -> bool:
        return uuid in self.enabled()

    def is_installed(self, uuid: str) -> bool:
        dirs = [Path.home() / ".local/share/gnome-shell/extensions",
                Path("/usr/share/gnome-shell/extensions"),
                Path("/usr/local/share/gnome-shell/extensions")]
        return any((d / uuid).is_dir() for d in dirs)

    def set_enabled(self, uuid: str, on: bool) -> None:
        if not self.available():
            return
        en = self.b.get_strv(SHELL, "enabled-extensions")
        dis = self.b.get_strv(SHELL, "disabled-extensions")
        if on:
            en = en + [uuid] if uuid not in en else en
            dis = [x for x in dis if x != uuid]
        else:
            en = [x for x in en if x != uuid]
            dis = dis + [uuid] if uuid not in dis else dis
        self.b.set_strv(SHELL, "enabled-extensions", en)
        self.b.set_strv(SHELL, "disabled-extensions", dis)

    # ----- chave geral das extensões -----
    def user_extensions_on(self) -> bool:
        """False quando a chave geral “desativar extensões” está ligada (nenhuma extensão nova roda)."""
        return not (self.available() and self.b.settings(SHELL).get_boolean("disable-user-extensions"))

    def set_user_extensions_on(self, on: bool) -> None:
        if self.available():
            self.b.settings(SHELL).set_boolean("disable-user-extensions", not on)

    def active(self) -> list[str]:
        """Extensões que estão funcionando agora (pergunta ao próprio GNOME Shell)."""
        if not has_command("gdbus"):
            return []
        out = subprocess.run(
            ["gdbus", "call", "--session", "--dest", "org.gnome.Shell.Extensions",
             "--object-path", "/org/gnome/Shell/Extensions",
             "--method", "org.gnome.Shell.Extensions.ListExtensions"],
            capture_output=True, text=True)
        found = re.findall(r"'uuid': <'([^']+)'>.*?'state': <(\S+?)>", out.stdout)
        return [u for u, st in found if st in ("1", "1.0")]
