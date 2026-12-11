"""Dock 3D (Cairo-Dock), espaço reservado, favoritos e a barra nativa do Zorin."""
from __future__ import annotations

import json
import shlex
import sys

from gi.repository import GLib

from gildeskkit.core import cairodock as cd
from gildeskkit.core import docktoggle
from gildeskkit.core.backend import Key
from gildeskkit.core.feature import Action, Feature, Slider, register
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
ZORIN_TASKBAR = "zorin-taskbar@zorinos.com"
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


# ---------------- desligar o Cairo-Dock de vez ----------------
@register
class CairoDockOff(Action):
    """Volta para a barra do Zorin: para o Cairo-Dock, tira do início automático e
    desliga o que depende dele (atalho Super+Shift+D e espaço reservado)."""

    id = "cairo-dock-off"
    title = "Desativar o Cairo-Dock por completo"
    subtitle = ("Fecha o Cairo-Dock, tira do início da sessão, desliga o atalho Super+Shift+D "
                "e religa a barra nativa do Zorin")
    category = "Dock"
    icon = "process-stop-symbolic"
    order = 5
    button_label = "Desativar"

    def run(self) -> str:
        done = []
        # funções do kit que dependem do Cairo-Dock (desligar devolve os valores originais)
        for cls in (DockToggleShortcut, DockReserveSpace, Dock3D):
            f = cls(self.ctx)
            try:
                if f.availability()[0] and f.is_enabled():
                    f.disable()
                    done.append(f.title)
            except Exception:
                pass
        # fecha o processo e tira qualquer entrada de início automático que sobrou
        if cd.is_running(cd.PROCESS):
            cd.stop()
        auto = cd.autostart_file().parent
        if auto.is_dir():
            for entry in auto.glob("*.desktop"):
                text = entry.read_text(errors="ignore")
                if "cairo-dock" in entry.name.lower() or "\nExec=cairo-dock" in text:
                    entry.unlink()
        # religa a barra nativa do Zorin
        ext = self.ctx.extensions
        if ext.is_installed(ZORIN_TASKBAR):
            if not ext.user_extensions_on():
                # Ligar a chave geral acordaria TODAS as extensões da lista; fica só com as que já rodam.
                keep = [u for u in ext.active() if u != ZORIN_TASKBAR]
                self.b.set_strv("org.gnome.shell", "enabled-extensions", keep)
                ext.set_user_extensions_on(True)
            ext.set_enabled(ZORIN_TASKBAR, True)
        return "Cairo-Dock desativado. A barra do Zorin voltou."


# ---------------- tamanho da barra nativa do Zorin ----------------
TASKBAR_DCONF = "/org/gnome/shell/extensions/zorin-taskbar/"


@register
class ZorinTaskbarSize(Slider):
    """Tamanho da Zorin Taskbar (barra ou dock nativo do Zorin OS), em todos os monitores.

    A extensão guarda o tamanho por monitor em `panel-sizes` (JSON) e usa `panel-size`
    quando o monitor não tem valor próprio. Mudamos os dois.
    """

    id = "zorin-taskbar-size"
    title = "Tamanho da barra do Zorin"
    subtitle = "Deixa a barra/dock nativa do Zorin OS menor ou maior, em todos os monitores"
    category = "Dock"
    icon = "zoom-out-symbolic"
    order = 6
    minimum, maximum, step, default = 24, 96, 2, 48
    unit = "px"
    marks = (32, 40, 48, 64)

    SIZES = Key(dconf_path=TASKBAR_DCONF + "panel-sizes")
    SIZE = Key(dconf_path=TASKBAR_DCONF + "panel-size")

    def check(self):
        if not self.ctx.extensions.is_installed(ZORIN_TASKBAR):
            return False, "Só aparece no Zorin OS (falta a extensão Zorin Taskbar)."
        if not self.b.dconf_available():
            return False, "Requer o comando dconf."
        return True, ""

    def _sizes(self) -> dict:
        raw = self.b.get(self.SIZES)
        if not raw:
            return {}
        try:
            data = json.loads(GLib.Variant.parse(None, raw, None, None).unpack())
            return data if isinstance(data, dict) else {}
        except (GLib.Error, ValueError, TypeError):
            return {}

    def get_value(self) -> int:
        for v in self._sizes().values():
            if isinstance(v, int) and v > 0:
                return v
        try:
            v = int(self.b.get(self.SIZE) or 0)
        except ValueError:
            v = 0
        return v if v > 0 else self.default

    def set_value(self, value: int) -> None:
        value = max(self.minimum, min(self.maximum, int(value)))
        sizes = self._sizes()
        self.remember_key(self.SIZES)  # guarda o original só na primeira vez
        self.remember_key(self.SIZE)
        self.b.set(self.SIZE, f"int32 {value}")
        self.b.set(self.SIZES, GLib.Variant("s", json.dumps({k: value for k in sizes})).print_(False))

    def reset_value(self) -> None:
        self.restore_key(self.SIZES)
        self.restore_key(self.SIZE)
        self.forget()
