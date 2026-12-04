"""Dock 3D (Cairo-Dock), espaço reservado para janelas e favoritos."""
from __future__ import annotations

import shlex
import sys

from gildeskkit.core import cairodock as cd
from gildeskkit.core import docktoggle
from gildeskkit.core.feature import Action, Feature, register
from gildeskkit.core.shortcuts import CustomShortcutFeature

# Docks/barras que brigariam com o Cairo-Dock
COMPETING_DOCKS = [
    "dash-to-dock@micxgx.gmail.com",
    "ubuntu-dock@ubuntu.com",
    "zorin-taskbar@zorinos.com",
    "zorin-dash@zorinos.com",
    "dash-to-panel@jderose9.github.com",
]
# Se não soubermos qual dock existia antes, religamos o primeiro instalado desta lista
FALLBACK_DOCKS = [
    "zorin-taskbar@zorinos.com",
    "ubuntu-dock@ubuntu.com",
    "dash-to-dock@micxgx.gmail.com",
]


class _CairoFeature(Feature):
    category = "Dock"
    requires_commands = (("cairo-dock", "cairo-dock"),)
    best_session = "x11"

    def opengl(self) -> bool:
        return bool(self.option("opengl", True))

    def _set_conf(self, values: dict[tuple[str, str], str]) -> None:
        """Grava valores no cairo-dock.conf guardando os originais."""
        if not cd.ensure_config(self.opengl()):
            raise RuntimeError("O Cairo-Dock não criou a configuração. Abra-o uma vez e tente de novo.")
        running = cd.is_running(cd.PROCESS)
        if running:
            cd.stop()
        conf = cd.ConfFile()
        for (group, key), value in values.items():
            self.remember(f"conf:{group}/{key}", conf.get(group, key))
            conf.set(group, key, value)
        conf.save()
        if running:
            cd.start(self.opengl())

    def _restore_conf(self) -> None:
        if not cd.conf_path().exists():
            return
        saved = {k: v for k, v in self.ctx.state.items(self.id).items() if k.startswith("conf:")}
        if not saved:
            return
        running = cd.is_running(cd.PROCESS)
        if running:
            cd.stop()
        conf = cd.ConfFile()
        for name, original in saved.items():
            group, key = name[5:].split("/", 1)
            if original is None:
                conf.remove(group, key)
            else:
                conf.set(group, key, original)
        conf.save()
        if running:
            cd.start(self.opengl())


@register
class Dock3D(_CairoFeature):
    id = "dock-3d"
    title = "Dock 3D estilo Mac (Cairo-Dock)"
    subtitle = "Dock em plano 3D, centralizado embaixo, abrindo com a sessão. Desliga docks concorrentes."
    icon = "view-app-grid-symbolic"
    order = 10

    def is_enabled(self) -> bool:
        return cd.autostart_enabled()

    def enable(self) -> None:
        # 1) desliga docks/barras que ficariam duplicados
        turned_off = [u for u in COMPETING_DOCKS if self.ctx.extensions.is_enabled(u)]
        self.remember("docks-turned-off", turned_off)
        for uuid in turned_off:
            self.ctx.extensions.set_enabled(uuid, False)
        # 2) visual 3D centralizado embaixo
        self._set_conf({
            ("Position", "screen border"): "0",
            ("Position", "alignment"): "0.5",
            ("Views", "main dock view"): self.option("view", "3D plane"),
        })
        # 3) inicia com a sessão e agora
        f = cd.autostart_file()
        self.remember("autostart-original", f.read_text() if f.exists() else None)
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(cd.autostart_text(self.opengl()))
        cd.start(self.opengl())

    def disable(self) -> None:
        cd.stop()
        self._restore_conf()
        f = cd.autostart_file()
        if f.exists():
            f.unlink()
        back_on = self.recall("docks-turned-off") or []
        if not back_on:
            installed = [u for u in FALLBACK_DOCKS if self.ctx.extensions.is_installed(u)]
            back_on = installed[:1]
        for uuid in back_on:
            self.ctx.extensions.set_enabled(uuid, True)
        self.forget()


@register
class DockReserveSpace(_CairoFeature):
    id = "dock-reserve-space"
    title = "Janelas não cobrem o dock"
    subtitle = "Reserva o espaço do dock: janelas maximizadas param acima dele"
    icon = "view-dual-symbolic"
    order = 20

    def is_enabled(self) -> bool:
        if not cd.conf_path().exists():
            return False
        return cd.ConfFile().get("Accessibility", "visibility") == cd.VISIBILITY["reserve-space"]

    def enable(self) -> None:
        self._set_conf({("Accessibility", "visibility"): cd.VISIBILITY["reserve-space"]})

    def disable(self) -> None:
        self._restore_conf()
        self.forget()


@register
class DockToggleShortcut(CustomShortcutFeature):
    """Super+Shift+D: dock fixo (janelas acima dele) <-> dock oculto (tela cheia).

    Depois de trocar, reajusta as janelas abertas só no monitor onde o dock está.
    """

    id = "dock-toggle"
    title = "Super+Shift+D: alternar dock fixo / tela cheia"
    subtitle = ("Fixo: janelas param acima do dock. Tela cheia: o dock some e aparece ao encostar "
                "o mouse embaixo. Reajusta as janelas abertas, com 1 ou mais monitores")
    category = "Dock"
    icon = "view-fullscreen-symbolic"
    order = 25
    default_binding = "<Super><Shift>d"
    slug = "dock-toggle"
    shortcut_name = "Alternar dock fixo / tela cheia (Gil Desk Kit)"
    requires_commands = (("cairo-dock", "cairo-dock"), ("wmctrl", "wmctrl"),
                         ("xprop", "x11-utils"), ("xwininfo", "x11-utils"))
    best_session = "x11"

    def cmd(self) -> str:
        # o próprio módulo roda sozinho, então o atalho não depende do PATH
        default = f"{shlex.quote(sys.executable)} {shlex.quote(docktoggle.__file__)}"
        return self.option("command", default)

    def command_matches(self, current: str) -> bool:
        return "docktoggle" in current or "dock-toggle" in current


@register
class DockFavorites(Action):
    id = "dock-favorites"
    title = "Copiar favoritos do GNOME para o dock"
    subtitle = "Adiciona ao Cairo-Dock os apps fixados no GNOME (sem duplicar)"
    category = "Dock"
    icon = "starred-symbolic"
    order = 30
    button_label = "Copiar"
    requires_commands = (("cairo-dock", "cairo-dock"),)
    requires_schemas = ("org.gnome.shell",)

    def run(self) -> str:
        if not cd.ensure_config():
            raise RuntimeError("Abra o Cairo-Dock uma vez antes de copiar os favoritos.")
        favorites = self.b.get_strv("org.gnome.shell", "favorite-apps")
        existing = cd.launcher_origins()
        added = 0
        for i, app in enumerate(favorites):
            if app in existing:
                continue
            cd.write_launcher(app, 50 + i)
            added += 1
        cd.restart_if_running()
        return f"{added} app(s) adicionados ao dock." if added else "Todos os favoritos já estavam no dock."
