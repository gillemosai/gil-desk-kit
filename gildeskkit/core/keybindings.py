"""Atalhos de teclado personalizados do GNOME (Configurações > Teclado > Atalhos).

O kit cria os próprios atalhos com o prefixo `gildeskkit-` no caminho dconf,
então nunca apaga atalhos do usuário. Quando um atalho do usuário usa a mesma
tecla, a tecla dele é guardada e devolvida ao desligar a função.
"""
from __future__ import annotations

from dataclasses import dataclass

from gildeskkit.core.backend import CUSTOM_KB_SCHEMA, MEDIA_KEYS, Backend

BASE = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/"
PREFIX = "gildeskkit-"


@dataclass
class CustomBinding:
    path: str
    name: str
    command: str
    binding: str

    @property
    def ours(self) -> bool:
        return self.path.rstrip("/").rsplit("/", 1)[-1].startswith(PREFIX)


def normalize(accel: str) -> str:
    """Compara atalhos sem diferenciar maiúsculas e apelidos (<Ctrl> = <Control>)."""
    a = accel.strip().lower()
    for alias, real in (("<ctrl>", "<control>"), ("<primary>", "<control>"),
                        ("<win>", "<super>"), ("<mod4>", "<super>")):
        a = a.replace(alias, real)
    mods = sorted(part + ">" for part in a.split(">")[:-1])
    return "".join(mods) + a.split(">")[-1]


class Keybindings:
    def __init__(self, backend: Backend) -> None:
        self.b = backend

    def available(self) -> bool:
        return self.b.schema_exists(MEDIA_KEYS) and self.b.schema_exists(CUSTOM_KB_SCHEMA)

    def _paths(self) -> list[str]:
        return self.b.get_strv(MEDIA_KEYS, "custom-keybindings")

    def _set_paths(self, paths: list[str]) -> None:
        self.b.set_strv(MEDIA_KEYS, "custom-keybindings", paths)

    def list(self) -> list[CustomBinding]:
        out = []
        for p in self._paths():
            s = self.b.settings(CUSTOM_KB_SCHEMA, p)
            out.append(CustomBinding(p, s.get_string("name"), s.get_string("command"),
                                     s.get_string("binding")))
        return out

    def path_for(self, slug: str) -> str:
        return f"{BASE}{PREFIX}{slug}/"

    def add(self, slug: str, name: str, command: str, binding: str) -> str:
        path = self.path_for(slug)
        s = self.b.settings(CUSTOM_KB_SCHEMA, path)
        s.set_string("name", name)
        s.set_string("command", command)
        s.set_string("binding", binding)
        paths = self._paths()
        if path not in paths:
            self._set_paths(paths + [path])
        return path

    def remove(self, slug: str) -> None:
        path = self.path_for(slug)
        s = self.b.settings(CUSTOM_KB_SCHEMA, path)
        for key in ("name", "command", "binding"):
            s.reset(key)
        self._set_paths([p for p in self._paths() if p != path])

    def exists(self, slug: str) -> bool:
        return self.path_for(slug) in self._paths()

    def get(self, slug: str) -> CustomBinding | None:
        path = self.path_for(slug)
        return next((c for c in self.list() if c.path == path), None)

    def conflicts(self, binding: str, ignore_slug: str | None = None) -> list[CustomBinding]:
        """Atalhos personalizados (de qualquer origem) usando a mesma tecla."""
        target = normalize(binding)
        ignore = self.path_for(ignore_slug) if ignore_slug else None
        return [c for c in self.list()
                if c.binding and normalize(c.binding) == target and c.path != ignore]

    def set_binding(self, path: str, binding: str) -> None:
        self.b.settings(CUSTOM_KB_SCHEMA, path).set_string("binding", binding)
