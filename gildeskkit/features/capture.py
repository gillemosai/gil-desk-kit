"""Capturas de tela: atalhos para capturar, salvar e desenhar na tela.

- Print (GNOME)        → captura nativa do GNOME (salva sozinha + área de transferência)
- Print (Windows 11)   → abre o Flameshot no Print Screen para copiar, desenhar e pôr setas
- Ctrl+Shift+Print     → janela clássica com opções + "Salvar como" (gnome-screenshot -i)
- Super+Shift+S        → captura com desenho/texto, estilo Windows (Flameshot)

Se algum atalho do usuário já usa a mesma tecla, a tecla dele é guardada e
devolvida quando a função é desligada.
"""
from __future__ import annotations

from gildeskkit.core.backend import Key
from gildeskkit.core.feature import register
from gildeskkit.core.keybindings import normalize
from gildeskkit.core.shortcuts import CustomShortcutFeature, ShortcutFeature

SHELL_KB = "org.gnome.shell.keybindings"
SHELL_CAPTURE_KEYS = (
    Key(SHELL_KB, "show-screenshot-ui"),
    Key(SHELL_KB, "screenshot"),
    Key(SHELL_KB, "screenshot-window"),
)


@register
class CaptureNative(ShortcutFeature):
    category = "Capturas de tela"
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
        win11 = CapturePrintAnnotate(self.ctx)
        if win11.is_enabled() and normalize(win11.binding()) == normalize(self.binding()):
            win11.disable()
        self._free_key(self.binding())
        self.remember_key(self.key)
        self.b.set(self.key, f"['{self.binding()}']")

    def disable(self) -> None:
        self.restore_key(self.key)
        self._give_back_keys()
        self.forget()


@register
class CapturePrintAnnotate(CustomShortcutFeature):
    category = "Capturas de tela"
    id = "capture-print-annotate"
    title = "Print: estilo Windows 11 (copiar, setas e desenho)"
    subtitle = "Aperte Print Screen para recortar, desenhar setas, escrever, marcar, borrar e copiar"
    icon = "document-edit-symbolic"
    order = 15
    default_binding = "Print"
    slug = "capture-print-annotate"
    command = "flameshot gui"
    shortcut_name = "Print Screen com desenho e setas (Gil Desk Kit)"
    requires_commands = (("flameshot", "flameshot"),)
    best_session = "x11"

    def _shell_conflicts(self, binding: str) -> bool:
        target = normalize(binding)
        for k in SHELL_CAPTURE_KEYS:
            if self.b.available(k) and any(
                normalize(v) == target for v in self.b.get_strv(k.schema, k.key)
            ):
                return True
        return False

    def is_enabled(self) -> bool:
        kb = self.ctx.keys.get(self.slug)
        if not (kb and kb.binding and self.command_matches(kb.command)):
            return False
        return not self._shell_conflicts(kb.binding)

    def enable(self) -> None:
        binding = self.binding()
        target = normalize(binding)
        for k in SHELL_CAPTURE_KEYS:
            if not self.b.available(k):
                continue
            vals = self.b.get_strv(k.schema, k.key)
            if any(normalize(v) == target for v in vals):
                self.remember_key(k)
                self.b.set_strv(k.schema, k.key, [v for v in vals if normalize(v) != target])
        super().enable()

    def disable(self) -> None:
        if self.ctx.keys.exists(self.slug):
            self.ctx.keys.remove(self.slug)
        for k in SHELL_CAPTURE_KEYS:
            if self.b.available(k) and self.ctx.state.has(self.id, k.ident):
                self.restore_key(k)
        self._give_back_keys()
        self.forget()


@register
class CaptureSaveAs(CustomShortcutFeature):
    category = "Capturas de tela"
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
class CaptureAnnotate(CustomShortcutFeature):
    category = "Capturas de tela"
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
