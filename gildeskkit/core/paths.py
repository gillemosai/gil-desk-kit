"""Locais de arquivos do Gil Desk Kit (seguindo o padrão XDG)."""
from __future__ import annotations

import os
from pathlib import Path


def _xdg(var: str, fallback: str) -> Path:
    return Path(os.environ.get(var) or Path.home() / fallback)


def config_dir() -> Path:
    return _xdg("XDG_CONFIG_HOME", ".config")


def data_dir() -> Path:
    return _xdg("XDG_DATA_HOME", ".local/share")


def state_dir() -> Path:
    return _xdg("XDG_STATE_HOME", ".local/state")


def kit_config_file() -> Path:
    """Preferências do usuário (atalhos, tamanhos...). Opcional."""
    return config_dir() / "gil-desk-kit" / "config.json"


def kit_state_file() -> Path:
    """Valores originais guardados para poder desfazer cada função."""
    return state_dir() / "gil-desk-kit" / "state.json"


def snapshots_dir() -> Path:
    return data_dir() / "gil-desk-kit" / "snapshots"


def plugins_dir() -> Path:
    """Funções extras do usuário (arquivos .py), carregadas automaticamente."""
    return data_dir() / "gil-desk-kit" / "plugins"


def autostart_dir() -> Path:
    return config_dir() / "autostart"


def cairo_dock_theme_dir() -> Path:
    return config_dir() / "cairo-dock" / "current_theme"


def theme_search_dirs() -> list[Path]:
    home = Path.home()
    return [home / ".themes", data_dir() / "themes", Path("/usr/share/themes")]


def icon_search_dirs() -> list[Path]:
    home = Path.home()
    return [home / ".icons", data_dir() / "icons", Path("/usr/share/icons")]


def find_theme(name: str, kind: str = "theme") -> Path | None:
    dirs = theme_search_dirs() if kind == "theme" else icon_search_dirs()
    for d in dirs:
        p = d / name
        if p.is_dir():
            return p
    return None
