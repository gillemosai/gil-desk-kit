"""Dock 3D (Cairo-Dock), espaço reservado, favoritos e a barra nativa do Zorin."""
from __future__ import annotations

import json
import shlex
import sys

from gi.repository import GLib

from gildeskkit.core import cairodock as cd
from gildeskkit.core import docktoggle
from gildeskkit.core.backend import Key
from gildeskkit.core.feature import Action, Choice, Feature, Slider, register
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
DASH_TO_DOCK = "dash-to-dock@micxgx.gmail.com"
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


# ---------------- barra nativa: estilo Mac ou estilo Windows ----------------
STYLE_MAC = "mac"
STYLE_WINDOWS = "windows"


def _turn_extensions(ctx, on: list[str], off: list[str]) -> None:
    """Liga/desliga extensões sem acordar as outras quando a chave geral está desligada."""
    ext = ctx.extensions
    for uuid in off:
        ext.set_enabled(uuid, False)
    if on and not ext.user_extensions_on():
        # Ligar a chave geral acordaria TODAS as extensões da lista; fica só com as que já rodam.
        keep = [u for u in ext.active() if u not in on and u not in off]
        ctx.backend.set_strv("org.gnome.shell", "enabled-extensions", keep)
        ext.set_user_extensions_on(True)
    for uuid in on:
        ext.set_enabled(uuid, True)


def apply_native_style(ctx, style: str) -> str:
    """Estilo Mac = barra superior do GNOME + Dash to Dock embaixo.
    Estilo Windows = Zorin Taskbar (barra única embaixo)."""
    ext = ctx.extensions
    if style == STYLE_MAC and ext.is_installed(DASH_TO_DOCK):
        _turn_extensions(ctx, on=[DASH_TO_DOCK], off=[ZORIN_TASKBAR])
        return STYLE_MAC
    if ext.is_installed(ZORIN_TASKBAR):
        _turn_extensions(ctx, on=[ZORIN_TASKBAR], off=[DASH_TO_DOCK])
        return STYLE_WINDOWS
    return ""


def current_native_style(ctx) -> str:
    ext = ctx.extensions
    if ext.is_enabled(ZORIN_TASKBAR):
        return STYLE_WINDOWS
    return STYLE_MAC


@register
class NativeDockStyle(Choice):
    id = "native-dock-style"
    title = "Barra nativa (sem o Cairo-Dock)"
    subtitle = "Escolha entre o visual de Mac e o de Windows. Vale quando o Cairo-Dock está desligado"
    category = "Dock"
    icon = "view-dual-symbolic"
    order = 6

    def check(self):
        ext = self.ctx.extensions
        if not (ext.is_installed(DASH_TO_DOCK) and ext.is_installed(ZORIN_TASKBAR)):
            return False, "Precisa do Dash to Dock e da Zorin Taskbar instalados."
        return True, ""

    def options(self) -> list[tuple[str, str]]:
        return [(STYLE_MAC, "Estilo Mac: barra em cima e dock centralizado embaixo"),
                (STYLE_WINDOWS, "Estilo Windows: barra única embaixo (Zorin Taskbar)")]

    def get_choice(self) -> str:
        return current_native_style(self.ctx)

    def set_choice(self, value: str) -> None:
        if value not in (STYLE_MAC, STYLE_WINDOWS):
            raise ValueError("Opções: mac, windows")
        self.remember_key(Key("org.gnome.shell", "enabled-extensions"))
        self.remember_key(Key("org.gnome.shell", "disabled-extensions"))
        apply_native_style(self.ctx, value)

    def reset_value(self) -> None:
        self.restore_key(Key("org.gnome.shell", "enabled-extensions"))
        self.restore_key(Key("org.gnome.shell", "disabled-extensions"))
        self.forget()


# ---------------- desligar o Cairo-Dock de vez ----------------
@register
class CairoDockOff(Action):
    """Volta para a barra nativa: para o Cairo-Dock, tira do início automático,
    desliga o que depende dele (atalho Super+Shift+D e espaço reservado) e religa
    o visual estilo Mac (barra em cima + Dash to Dock)."""

    id = "cairo-dock-off"
    title = "Desativar o Cairo-Dock por completo"
    subtitle = ("Fecha o Cairo-Dock, tira do início da sessão, desliga o Super+Shift+D "
                "e volta a barra em cima com o dock centralizado embaixo (estilo Mac)")
    category = "Dock"
    icon = "process-stop-symbolic"
    order = 5
    button_label = "Desativar"

    def run(self) -> str:
        # funções do kit que dependem do Cairo-Dock (desligar devolve os valores originais)
        for cls in (DockToggleShortcut, DockReserveSpace, Dock3D):
            f = cls(self.ctx)
            try:
                if f.availability()[0] and f.is_enabled():
                    f.disable()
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
        style = apply_native_style(self.ctx, self.option("style", STYLE_MAC))
        if style == STYLE_MAC:
            return "Cairo-Dock desativado. Voltou a barra em cima com o dock embaixo (estilo Mac)."
        if style == STYLE_WINDOWS:
            return "Cairo-Dock desativado. A barra do Zorin voltou."
        return "Cairo-Dock desativado."


# ---------------- tamanho do dock/barra nativa ----------------
TASKBAR_DCONF = "/org/gnome/shell/extensions/zorin-taskbar/"
DASH_DCONF = "/org/gnome/shell/extensions/dash-to-dock/"


@register
class NativeDockSize(Slider):
    """Tamanho do dock nativo que estiver em uso.

    Estilo Mac: tamanho dos ícones do Dash to Dock (`dash-max-icon-size`).
    Estilo Windows: altura da Zorin Taskbar. Ela guarda o tamanho por monitor em
    `panel-sizes` (JSON) e usa `panel-size` quando o monitor não tem valor próprio.
    """

    id = "native-dock-size"
    title = "Tamanho do dock nativo"
    subtitle = "Deixa o dock (ou a barra do Zorin) menor ou maior, em todos os monitores"
    category = "Dock"
    icon = "zoom-out-symbolic"
    order = 7
    minimum, maximum, step, default = 24, 96, 2, 48
    unit = "px"
    marks = (32, 40, 48, 64)

    DASH = Key(dconf_path=DASH_DCONF + "dash-max-icon-size")
    SIZES = Key(dconf_path=TASKBAR_DCONF + "panel-sizes")
    SIZE = Key(dconf_path=TASKBAR_DCONF + "panel-size")

    def check(self):
        ext = self.ctx.extensions
        if not (ext.is_installed(DASH_TO_DOCK) or ext.is_installed(ZORIN_TASKBAR)):
            return False, "Precisa do Dash to Dock ou da Zorin Taskbar."
        if not self.b.dconf_available():
            return False, "Requer o comando dconf."
        return True, ""

    def _mac(self) -> bool:
        ext = self.ctx.extensions
        return current_native_style(self.ctx) == STYLE_MAC and ext.is_installed(DASH_TO_DOCK)

    def _sizes(self) -> dict:
        raw = self.b.get(self.SIZES)
        if not raw:
            return {}
        try:
            data = json.loads(GLib.Variant.parse(None, raw, None, None).unpack())
            return data if isinstance(data, dict) else {}
        except (GLib.Error, ValueError, TypeError):
            return {}

    @staticmethod
    def _int(text) -> int:
        try:
            return int(str(text).split()[-1]) if text else 0
        except ValueError:
            return 0

    def get_value(self) -> int:
        if self._mac():
            v = self._int(self.b.get(self.DASH))
            return v if v > 0 else self.default
        for v in self._sizes().values():
            if isinstance(v, int) and v > 0:
                return v
        v = self._int(self.b.get(self.SIZE))
        return v if v > 0 else self.default

    def set_value(self, value: int) -> None:
        value = max(self.minimum, min(self.maximum, int(value)))
        if self._mac():
            self.remember_key(self.DASH)  # guarda o original só na primeira vez
            self.b.set(self.DASH, f"int32 {value}")
            return
        sizes = self._sizes()
        self.remember_key(self.SIZES)
        self.remember_key(self.SIZE)
        self.b.set(self.SIZE, f"int32 {value}")
        self.b.set(self.SIZES, GLib.Variant("s", json.dumps({k: value for k in sizes})).print_(False))

    def reset_value(self) -> None:
        for k in (self.DASH, self.SIZES, self.SIZE):
            if self.ctx.state.has(self.id, k.ident):
                self.restore_key(k)
        self.forget()
