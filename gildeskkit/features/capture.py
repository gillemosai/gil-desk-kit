"""Capturas de tela: 3 tipos, cada um com o seu atalho.

- Print                → captura nativa do GNOME (salva sozinha + área de transferência)
- Ctrl+Shift+Print     → janela clássica com opções + "Salvar como" (gnome-screenshot -i)
- Super+Shift+S        → captura com desenho/texto, estilo Windows (Flameshot)

Se algum atalho do usuário já usa a mesma tecla, a tecla dele é guardada e
devolvida quando a função é desligada.
"""
from __future__ import annotations

from gildeskkit.core.backend import Key
from gildeskkit.core.feature import Feature, register

SHELL_KB = "org.gnome.shell.keybindings"


class _ShortcutFeature(Feature):
    category = "Capturas de tela"
    default_binding = ""

    def binding(self) -> str:
        return self.option("binding", self.default_binding)

    def _free_key(self, binding: str, ignore_slug: str | None = None) -> None:
        """Tira a tecla de atalhos personalizados que a usam (guardando para depois)."""
        for c in self.ctx.keys.conflicts(binding, ignore_slug):
            self.remember(f"freed:{c.path}", c.binding)
            self.ctx.keys.set_binding(c.path, "")

    def _give_back_keys(self) -> None:
        for name, binding in self.ctx.state.items(self.id).items():
            if name.startswith("freed:"):
                path = name[len("freed:"):]
                if path in [c.path for c in self.ctx.keys.list()]:
                    self.ctx.keys.set_binding(path, binding)


@register
class CaptureNative(_ShortcutFeature):
    id = "capture-native"
    title = "Print: captura rápida do GNOME"
    subtitle = "Área, janela ou tela inteira. Salva sozinha em Imagens/Capturas de tela e copia"
    icon = "applets-screenshooter-symbolic"
    order = 10
    default_binding = "Print"
    requires_schemas = (SHELL_KB,)

    @property
    def key(self) -> Key:
        return Key(SHELL_KB, "show-screenshot-ui")

    def is_enabled(self) -> bool:
        return self.b.equals(self.key, f"['{self.binding()}']") and not self.ctx.keys.conflicts(self.binding())

    def enable(self) -> None:
        self._free_key(self.binding())
        self.remember_key(self.key)
        self.b.set(self.key, f"['{self.binding()}']")

    def disable(self) -> None:
        self.restore_key(self.key)
        self._give_back_keys()
        self.forget()


class _CustomShortcut(_ShortcutFeature):
    slug = ""
    command = ""
    shortcut_name = ""

    def check(self):
        if not self.ctx.keys.available():
            return False, "Atalhos personalizados do GNOME não disponíveis."
        return True, ""

    def cmd(self) -> str:
        return self.option("command", self.command)

    def is_enabled(self) -> bool:
        kb = self.ctx.keys.get(self.slug)
        return bool(kb and kb.binding and kb.command == self.cmd())

    def enable(self) -> None:
        self._free_key(self.binding(), ignore_slug=self.slug)
        self.ctx.keys.add(self.slug, self.shortcut_name, self.cmd(), self.binding())

    def disable(self) -> None:
        if self.ctx.keys.exists(self.slug):
            self.ctx.keys.remove(self.slug)
        self._give_back_keys()
        self.forget()


@register
class CaptureSaveAs(_CustomShortcut):
    id = "capture-saveas"
    title = "Ctrl+Shift+Print: capturar e escolher onde salvar"
    subtitle = "Janela clássica (área, janela ou tela) e depois “Salvar como”"
    icon = "document-save-as-symbolic"
    order = 20
    default_binding = "<Control><Shift>Print"
    slug = "capture-saveas"
    command = "gnome-screenshot -i"
    shortcut_name = "Captura com Salvar como (Gil Desk Kit)"
    requires_commands = (("gnome-screenshot", "gnome-screenshot"),)


@register
class CaptureAnnotate(_CustomShortcut):
    id = "capture-annotate"
    title = "Super+Shift+S: capturar e desenhar/escrever"
    subtitle = "Estilo Ferramenta de Captura do Windows: setas, texto, marca-texto, numeração e borrão"
    icon = "document-edit-symbolic"
    order = 30
    default_binding = "<Super><Shift>s"
    slug = "capture-annotate"
    command = "flameshot gui"
    shortcut_name = "Captura com anotação (Gil Desk Kit)"
    requires_commands = (("flameshot", "flameshot"),)
    best_session = "x11"
