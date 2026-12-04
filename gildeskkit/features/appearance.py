"""Aparência: tema, ícones, cursor e botões das janelas no estilo macOS."""
from __future__ import annotations

from gildeskkit.core import paths
from gildeskkit.core.backend import Key
from gildeskkit.core.feature import Feature, GSettingsFeature, register

IFACE = "org.gnome.desktop.interface"
WM = "org.gnome.desktop.wm.preferences"
USER_THEME_EXT = "user-theme@gnome-shell-extensions.gcampax.github.com"
USER_THEME_NAME = Key(dconf_path="/org/gnome/shell/extensions/user-theme/name")
INSTALL_THEMES = "rode ./install.sh (ele baixa os temas)"


@register
class WhiteSurTheme(Feature):
    id = "theme-whitesur"
    title = "Tema WhiteSur (janelas e painel)"
    subtitle = "Visual estilo macOS nas janelas e no painel superior"
    category = "Aparência"
    icon = "applications-graphics-symbolic"
    order = 10

    def variant(self) -> str:
        return self.option("variant", "Dark")  # "Dark" ou "Light"

    def theme_name(self) -> str:
        return f"WhiteSur-{self.variant()}"

    def _keys(self) -> list[tuple[Key, str]]:
        dark = self.variant().lower() == "dark"
        pairs = [(Key(IFACE, "gtk-theme"), f"'{self.theme_name()}'")]
        if self.b.key_exists(IFACE, "color-scheme"):
            pairs.append((Key(IFACE, "color-scheme"), "'prefer-dark'" if dark else "'default'"))
        return pairs

    def check(self):
        if not paths.find_theme(self.theme_name()):
            return False, f"Tema {self.theme_name()} não encontrado: {INSTALL_THEMES}"
        return True, ""

    def _shell_theme_possible(self) -> bool:
        return self.ctx.extensions.is_installed(USER_THEME_EXT) and self.b.dconf_available()

    def is_enabled(self) -> bool:
        return all(self.b.equals(k, v) for k, v in self._keys())

    def enable(self) -> None:
        for k, v in self._keys():
            self.remember_key(k)
            self.b.set(k, v)
        if self._shell_theme_possible():
            self.remember("user-theme-ext", self.ctx.extensions.is_enabled(USER_THEME_EXT))
            self.ctx.extensions.set_enabled(USER_THEME_EXT, True)
            self.remember_key(USER_THEME_NAME)
            self.b.set(USER_THEME_NAME, f"'{self.theme_name()}'")

    def disable(self) -> None:
        for k, _ in self._keys():
            self.restore_key(k)
        if self._shell_theme_possible():
            self.restore_key(USER_THEME_NAME)
            if self.recall("user-theme-ext") is False:
                self.ctx.extensions.set_enabled(USER_THEME_EXT, False)
        self.forget()


@register
class WhiteSurIcons(GSettingsFeature):
    id = "icons-whitesur"
    title = "Ícones WhiteSur"
    subtitle = "Ícones de pastas e apps no estilo macOS"
    category = "Aparência"
    icon = "folder-pictures-symbolic"
    order = 20

    def icon_theme(self) -> str:
        return self.option("name", "WhiteSur-dark")

    def check(self):
        if not paths.find_theme(self.icon_theme(), "icons"):
            return False, f"Ícones {self.icon_theme()} não encontrados: {INSTALL_THEMES}"
        return super().check()

    def targets(self):
        return [(Key(IFACE, "icon-theme"), f"'{self.icon_theme()}'")]


@register
class McMojaveCursor(GSettingsFeature):
    id = "cursor-mcmojave"
    title = "Cursor McMojave"
    subtitle = "Ponteiro do mouse no estilo macOS"
    category = "Aparência"
    icon = "input-mouse-symbolic"
    order = 30

    def cursor(self) -> str:
        return self.option("name", "McMojave-cursors")

    def check(self):
        if not paths.find_theme(self.cursor(), "icons"):
            return False, f"Cursor {self.cursor()} não encontrado: {INSTALL_THEMES}"
        return super().check()

    def targets(self):
        return [(Key(IFACE, "cursor-theme"), f"'{self.cursor()}'")]


@register
class ButtonsLeft(GSettingsFeature):
    id = "buttons-left"
    title = "Botões das janelas à esquerda"
    subtitle = "Fechar, minimizar e maximizar no canto esquerdo, como no Mac"
    category = "Aparência"
    icon = "window-close-symbolic"
    order = 40

    def targets(self):
        return [(Key(WM, "button-layout"), f"'{self.option('layout', 'close,minimize,maximize:')}'")]
