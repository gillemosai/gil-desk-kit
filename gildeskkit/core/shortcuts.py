"""Bases para funções que criam atalhos de teclado.

Use CustomShortcutFeature para "tecla → comando". A tecla do usuário que já
estiver em uso é guardada e devolvida ao desligar; atalhos do usuário nunca são
apagados.
"""
from __future__ import annotations

from typing import ClassVar

from gildeskkit.core.feature import Feature


class ShortcutFeature(Feature):
    default_binding: ClassVar[str] = ""

    def binding(self) -> str:
        return self.option("binding", self.default_binding)

    def _free_key(self, binding: str, ignore_slug: str | None = None) -> None:
        """Tira a tecla de atalhos personalizados que a usam (guardando para depois)."""
        for c in self.ctx.keys.conflicts(binding, ignore_slug):
            self.remember(f"freed:{c.path}", c.binding)
            self.ctx.keys.set_binding(c.path, "")

    def _give_back_keys(self) -> None:
        current = [c.path for c in self.ctx.keys.list()]
        for name, binding in self.ctx.state.items(self.id).items():
            if name.startswith("freed:"):
                path = name[len("freed:"):]
                if path in current:
                    self.ctx.keys.set_binding(path, binding)


class CustomShortcutFeature(ShortcutFeature):
    """Atalho personalizado do GNOME: tecla → comando."""

    slug: ClassVar[str] = ""
    command: ClassVar[str] = ""
    shortcut_name: ClassVar[str] = ""

    def check(self):
        if not self.ctx.keys.available():
            return False, "Atalhos personalizados do GNOME não disponíveis."
        return True, ""

    def cmd(self) -> str:
        return self.option("command", self.command)

    def command_matches(self, current: str) -> bool:
        return current == self.cmd()

    def is_enabled(self) -> bool:
        kb = self.ctx.keys.get(self.slug)
        return bool(kb and kb.binding and self.command_matches(kb.command))

    def enable(self) -> None:
        self._free_key(self.binding(), ignore_slug=self.slug)
        self.ctx.keys.add(self.slug, self.shortcut_name, self.cmd(), self.binding())

    def disable(self) -> None:
        if self.ctx.keys.exists(self.slug):
            self.ctx.keys.remove(self.slug)
        self._give_back_keys()
        self.forget()
