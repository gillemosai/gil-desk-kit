"""Miniaturas na janela de abrir arquivos (xdg-desktop-portal-kde + KIO).

No GNOME 42–46 (Zorin OS 17/18, Ubuntu 22.04/24.04), o seletor de arquivos
padrão do GTK4 não gera miniaturas sob demanda: só exibe o que o app Arquivos
(Nautilus) já tiver gerado antes.

Trocar apenas a interface FileChooser do xdg-desktop-portal para o backend KDE
(com Show Inline Previews ligado no kdeglobals) faz o navegador e os demais
apps mostrarem miniaturas de imagens e vídeos em qualquer pasta na hora,
inclusive em discos externos, sem depender de abrir o Arquivos antes.
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

from gildeskkit.core import paths
from gildeskkit.core.system import desktop, has_command, package_manager

PORTAL_SECTION = "preferred"
PORTAL_KEY = "org.freedesktop.impl.portal.FileChooser"
SECRET_KEY = "org.freedesktop.impl.portal.Secret"

DIALOG_SECTION = "KFileDialog Settings"
PREVIEW_SECTION = "PreviewSettings"

DEFAULT_ICON_SIZE = 128

DEFAULT_PREVIEW_PLUGINS = (
    "imagethumbnail",
    "jpegthumbnail",
    "svgthumbnail",
    "ffmpegthumbs",
    "gsthumbnail",
    "rawthumbnail",
    "exrthumbnail",
    "opendocumentthumbnail",
    "ebookthumbnail",
    "comicbookthumbnail",
    "djvuthumbnail",
    "audiothumbnail",
    "directorythumbnail",
    "textthumbnail",
)

_PORTAL_DESCRIPTORS = (
    Path("/usr/share/xdg-desktop-portal/portals/kde.portal"),
    Path("/usr/local/share/xdg-desktop-portal/portals/kde.portal"),
)

_PORTAL_BINARIES = (
    Path("/usr/lib/x86_64-linux-gnu/libexec/xdg-desktop-portal-kde"),
    Path("/usr/lib/aarch64-linux-gnu/libexec/xdg-desktop-portal-kde"),
    Path("/usr/libexec/xdg-desktop-portal-kde"),
    Path("/usr/lib/xdg-desktop-portal-kde"),
    Path("/usr/lib64/libexec/xdg-desktop-portal-kde"),
)

_LIB_BASES = (
    Path("/usr/lib/x86_64-linux-gnu"),
    Path("/usr/lib/aarch64-linux-gnu"),
    Path("/usr/lib64"),
    Path("/usr/lib"),
)


# ---------------- caminhos ----------------
def portal_conf_path(current_desktop: str | None = None) -> Path:
    """Arquivo de portal de maior prioridade para o ambiente atual.

    xdg-desktop-portal procura `<desktop>-portals.conf` usando os nomes em
    $XDG_CURRENT_DESKTOP (ex.: `zorin:GNOME` -> `zorin-portals.conf`) antes de
    cair em `portals.conf`.
    """
    raw = desktop() if current_desktop is None else current_desktop
    tokens = [t.strip().lower() for t in raw.split(":") if t.strip()]
    filename = f"{tokens[0]}-portals.conf" if tokens else "portals.conf"
    return paths.config_dir() / "xdg-desktop-portal" / filename


def kdeglobals_path() -> Path:
    return paths.config_dir() / "kdeglobals"


def portal_kderc_path() -> Path:
    return paths.config_dir() / "xdg-desktop-portal-kderc"


# ---------------- detecção de pacotes ----------------
def kde_portal_installed() -> bool:
    return any(p.is_file() for p in _PORTAL_DESCRIPTORS) or any(p.is_file() for p in _PORTAL_BINARIES)


def _thumbnailer_qt_version() -> str | None:
    """Retorna 'qt6' ou 'qt5' conforme o plugin kio/thumbnail.so instalado."""
    for qt, kf in (("qt6", "kf6"), ("qt5", "kf5")):
        for base in _LIB_BASES:
            for cand in (
                base / qt / "plugins" / kf / "kio" / "thumbnail.so",
                base / "plugins" / kf / "kio" / "thumbnail.so",
            ):
                if cand.is_file():
                    return qt
    return None


def kio_thumbnailer_installed() -> bool:
    return _thumbnailer_qt_version() is not None


def webp_plugin_installed() -> bool:
    """Verifica se o Qt usado pelo portal KDE consegue decodificar imagens .webp."""
    qt = _thumbnailer_qt_version()
    versions = (qt,) if qt else ("qt6", "qt5")
    for ver in versions:
        for base in _LIB_BASES:
            for cand in (
                base / ver / "plugins" / "imageformats" / "libqwebp.so",
                base / "plugins" / "imageformats" / "libqwebp.so",
            ):
                if cand.is_file():
                    return True
    return False


def install_packages_hint() -> str:
    pm = package_manager()
    cmds = {
        "apt-get": "sudo apt install xdg-desktop-portal-kde kio-extras ffmpegthumbs qt5-image-formats-plugins",
        "dnf": "sudo dnf install xdg-desktop-portal-kde kio-extras ffmpegthumbs qt6-qtimageformats",
        "pacman": "sudo pacman -S xdg-desktop-portal-kde kio-extras ffmpegthumbs qt6-imageformats",
        "zypper": "sudo zypper install xdg-desktop-portal-kde kio-extras ffmpegthumbs qt6-imageformats",
    }
    return cmds.get(pm, "instale xdg-desktop-portal-kde, kio-extras e ffmpegthumbs")


def webp_install_hint() -> str:
    pm = package_manager()
    qt = _thumbnailer_qt_version() or "qt5"
    cmds = {
        "apt-get": f"sudo apt install {qt}-image-formats-plugins",
        "dnf": "sudo dnf install qt6-qtimageformats" if qt == "qt6" else "sudo dnf install qt5-qtimageformats",
        "pacman": "sudo pacman -S qt6-imageformats" if qt == "qt6" else "sudo pacman -S qt5-imageformats",
        "zypper": "sudo zypper install qt6-imageformats" if qt == "qt6" else "sudo zypper install libqt5-qtimageformats",
    }
    return cmds.get(pm, f"instale o plugin de imagens WebP do {qt.upper()}")


# ---------------- editor INI compatível com KDE ----------------
class IniFile:
    """Edita arquivos INI/KDE preservando comentários, ordem e seções como [A][B].

    Não usa configparser nem GLib.KeyFile porque o `kdeglobals` usa chaves com
    espaços, sufixos `[$e]` e cabeçalhos com múltiplos colchetes como
    `[Colors:Header][Inactive]`.
    """

    def __init__(self, path: Path) -> None:
        self.path = path
        if path.is_file():
            self._lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
        else:
            self._lines = []

    @staticmethod
    def _section_name(line: str) -> str | None:
        s = line.strip()
        if s.startswith("[") and s.endswith("]") and len(s) >= 2:
            # Só considera seção simples `[Nome]` se não houver `][` no meio
            inner = s[1:-1]
            if "][" not in inner:
                return inner
            return s  # mantém cabeçalhos compostos isolados
        return None

    def _section_bounds(self, section: str) -> tuple[int, int] | None:
        """Retorna (índice_do_cabeçalho, índice_exclusivo_do_fim) da seção."""
        start = None
        for i, line in enumerate(self._lines):
            sec = self._section_name(line)
            if sec is not None:
                if start is not None:
                    return start, i
                if sec == section:
                    start = i
        if start is not None:
            return start, len(self._lines)
        return None

    def get(self, section: str, key: str) -> str | None:
        bounds = self._section_bounds(section)
        if bounds is None:
            return None
        start, end = bounds
        prefix = f"{key}="
        for line in self._lines[start + 1:end]:
            stripped = line.lstrip()
            if stripped.startswith(("#", ";")):
                continue
            if line.startswith(prefix):
                return line[len(prefix):]
        return None

    def set(self, section: str, key: str, value: str) -> None:
        bounds = self._section_bounds(section)
        new_line = f"{key}={value}"
        if bounds is None:
            if self._lines and self._lines[-1].strip():
                self._lines.append("")
            self._lines.append(f"[{section}]")
            self._lines.append(new_line)
            return

        start, end = bounds
        prefix = f"{key}="
        found_idx = None
        to_delete: list[int] = []
        for i in range(start + 1, end):
            stripped = self._lines[i].lstrip()
            if stripped.startswith(("#", ";")):
                continue
            if self._lines[i].startswith(prefix):
                if found_idx is None:
                    found_idx = i
                else:
                    to_delete.append(i)

        if found_idx is not None:
            self._lines[found_idx] = new_line
            for idx in reversed(to_delete):
                del self._lines[idx]
            return

        # Insere antes de eventuais linhas em branco no fim da seção
        insert_at = end
        while insert_at > start + 1 and not self._lines[insert_at - 1].strip():
            insert_at -= 1
        self._lines.insert(insert_at, new_line)

    def remove(self, section: str, key: str) -> None:
        bounds = self._section_bounds(section)
        if bounds is None:
            return
        start, end = bounds
        prefix = f"{key}="
        for i in range(end - 1, start, -1):
            stripped = self._lines[i].lstrip()
            if stripped.startswith(("#", ";")):
                continue
            if self._lines[i].startswith(prefix):
                del self._lines[i]

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        mode = self.path.stat().st_mode & 0o777 if self.path.exists() else None
        text = "\n".join(self._lines)
        if text and not text.endswith("\n"):
            text += "\n"
        self.path.write_text(text, encoding="utf-8")
        if mode is not None:
            try:
                os.chmod(self.path, mode)
            except OSError:
                pass


# ---------------- helpers de alto nível ----------------
def merge_preview_plugins(existing: str | None) -> str:
    items = [p.strip() for p in (existing or "").split(",") if p.strip()]
    seen = set(items)
    for plugin in DEFAULT_PREVIEW_PLUGINS:
        if plugin not in seen:
            items.append(plugin)
            seen.add(plugin)
    return ",".join(items)


def portal_uses_kde(path: Path | None = None) -> bool:
    p = path or portal_conf_path()
    if not p.is_file():
        return False
    val = IniFile(p).get(PORTAL_SECTION, PORTAL_KEY) or ""
    backends = [b.strip().lower() for b in val.split(";") if b.strip()]
    return bool(backends) and backends[0] == "kde"


def inline_previews_enabled(kdeglobals: Path | None = None, kderc: Path | None = None) -> bool:
    kg = IniFile(kdeglobals or kdeglobals_path())
    rc = IniFile(kderc or portal_kderc_path())
    override = rc.get(DIALOG_SECTION, "Show Inline Previews")
    if override is not None:
        return override.strip().lower() == "true"
    val = kg.get(DIALOG_SECTION, "Show Inline Previews")
    return (val or "").strip().lower() == "true"


def read_icon_size(kderc: Path | None = None, default: int = DEFAULT_ICON_SIZE) -> int:
    val = IniFile(kderc or portal_kderc_path()).get(DIALOG_SECTION, "iconViewIconSize")
    if val is None:
        return default
    try:
        return int(val.strip())
    except ValueError:
        return default


def write_icon_size(size: int, kderc: Path | None = None) -> None:
    rc = IniFile(kderc or portal_kderc_path())
    rc.set(DIALOG_SECTION, "iconViewIconSize", str(int(size)))
    rc.save()


def configure_portal_kde(path: Path | None = None) -> None:
    p = path or portal_conf_path()
    existed = p.is_file()
    ini = IniFile(p)
    if not ini.get(PORTAL_SECTION, "default"):
        ini.set(PORTAL_SECTION, "default", "gnome;gtk;")
    if not existed and not ini.get(PORTAL_SECTION, SECRET_KEY):
        ini.set(PORTAL_SECTION, SECRET_KEY, "gnome-keyring;")
    ini.set(PORTAL_SECTION, PORTAL_KEY, "kde;")
    ini.save()


def restart_portals(include_main: bool = True) -> None:
    """Reinicia os serviços do xdg-desktop-portal para aplicar na hora."""
    if not has_command("systemctl"):
        return
    services = ["plasma-xdg-desktop-portal-kde.service"]
    if include_main:
        services.append("xdg-desktop-portal.service")
    for svc in services:
        action = "restart" if svc == "xdg-desktop-portal.service" else "try-restart"
        try:
            subprocess.run(["systemctl", "--user", action, svc],
                           capture_output=True, text=True, timeout=10)
        except (OSError, subprocess.SubprocessError):
            pass
