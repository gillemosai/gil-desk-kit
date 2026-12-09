"""Organizador de janelas por zonas (estilo FancyZones do Windows).

Usa a extensão Zorin Tiling Shell, que já vem no Zorin OS. Veja core/tiling.py.

Como usar depois de ligar:
  * Segure Ctrl e arraste uma janela: as zonas aparecem; solte numa delas.
  * Super + setas: move a janela de zona em zona.
  * Segure Ctrl+Alt (ou a tecla escolhida para “várias zonas”) para ocupar mais de uma zona.
  * Em vários monitores, cada tela tem as suas zonas.
"""
from __future__ import annotations

import subprocess

from gi.repository import Gio, GLib

from gildeskkit.core import tiling as tl
from gildeskkit.core.backend import Key
from gildeskkit.core.feature import Action, Choice, Feature, Slider, register
from gildeskkit.core.system import has_command, monitor_count

CATEGORY = "Organizador de janelas"

K = {name: Key(tl.SCHEMA, name) for name in (
    "show-indicator", "enable-tiling-system", "enable-snap-assist", "selected-layouts",
    "tiling-system-activation-key", "inner-gaps", "outer-gaps",
    "cycle-layouts", "cycle-layouts-backward")}

CYCLE_NEXT = "<Super><Control>Right"
CYCLE_PREV = "<Super><Control>Left"


class _Tiling:
    """Peças comuns às funções do organizador."""

    requires_schemas = (tl.SCHEMA,)
    category = CATEGORY

    def check(self):
        if not self.ctx.extensions.is_installed(tl.UUID):
            return False, ("Falta a extensão Zorin Tiling Shell (ela já vem no Zorin OS). "
                           "Em outro sistema, instale o Tiling Shell pelo app Extensões.")
        return True, ""

    @property
    def gs(self):
        return self.b.settings(tl.SCHEMA)

    def read_layouts(self) -> list[dict]:
        return tl.load_layouts(self.gs.get_string("layouts-json"))

    def ensure_presets(self) -> list[dict]:
        """Garante que os layouts prontos existam, sem mexer nos do usuário."""
        merged, changed = tl.merge_layouts(self.read_layouts(), tl.presets())
        if changed:
            self.gs.set_string("layouts-json", tl.dump_layouts(merged))
        return merged

    def selected(self) -> list[list[str]]:
        return [list(m) for m in self.gs.get_value("selected-layouts").unpack()]


@register
class WindowZones(_Tiling, Feature):
    id = "window-zones"
    title = "Organizador de janelas (zonas)"
    subtitle = ("Segure Ctrl e arraste a janela para encaixar numa zona; Super + setas move "
                "de zona em zona. Funciona em vários monitores.")
    icon = "view-grid-symbolic"
    order = 10

    def is_enabled(self) -> bool:
        ext = self.ctx.extensions
        return ext.is_enabled(tl.UUID) and ext.user_extensions_on()

    def enable(self) -> None:
        for name in ("show-indicator", "enable-tiling-system", "enable-snap-assist",
                     "cycle-layouts", "cycle-layouts-backward"):
            self.remember_key(K[name])
        self.ensure_presets()
        self.b.set(K["enable-tiling-system"], "true")
        self.b.set(K["enable-snap-assist"], "true")
        self.b.set(K["show-indicator"], "true")  # ícone no painel para trocar de layout
        self.b.set(K["cycle-layouts"], f"['{CYCLE_NEXT}']")
        self.b.set(K["cycle-layouts-backward"], f"['{CYCLE_PREV}']")
        if not any(self.selected()):
            self._select(tl.PRESET_IDS[0])
        ext = self.ctx.extensions
        if not ext.user_extensions_on():
            # A chave geral das extensões está desligada. Ligá-la acordaria TODAS as extensões
            # da lista (menu, ícones, efeitos...), então a lista fica só com as que já funcionam.
            keep = [u for u in ext.active() if u != tl.UUID]
            self.b.set_strv("org.gnome.shell", "enabled-extensions", keep)
            ext.set_enabled(tl.UUID, True)
            ext.set_user_extensions_on(True)
        else:
            ext.set_enabled(tl.UUID, True)

    def disable(self) -> None:
        # Só tira o organizador; não mexe nas outras extensões que já estão funcionando.
        self.ctx.extensions.set_enabled(tl.UUID, False)
        for name in ("show-indicator", "enable-tiling-system", "enable-snap-assist",
                     "cycle-layouts", "cycle-layouts-backward"):
            self.restore_key(K[name])
        # Os layouts (inclusive os que o Gil criou) ficam guardados para a próxima vez.
        self.forget()

    def _select(self, layout_id: str) -> None:
        matrix = tl.selected_matrix(layout_id, self.selected(), monitor_count(),
                                    self.b.settings("org.gnome.desktop.wm.preferences")
                                    .get_int("num-workspaces")
                                    if self.b.schema_exists("org.gnome.desktop.wm.preferences") else 1)
        self.gs.set_value("selected-layouts", GLib.Variant("aas", matrix))
        Gio.Settings.sync()


@register
class ZonesLayout(_Tiling, Choice):
    id = "window-zones-layout"
    title = "Layout das zonas"
    subtitle = "Escolha como a tela é dividida (vale para todos os monitores)"
    icon = "view-dual-symbolic"
    order = 11

    def options(self) -> list[tuple[str, str]]:
        layouts = tl.merge_layouts(self.read_layouts(), tl.presets())[0]
        return [(l["id"], l["id"]) for l in layouts]

    def get_choice(self) -> str:
        sel = [x for m in self.selected() for x in m]
        return sel[0] if sel else tl.PRESET_IDS[0]

    def set_choice(self, value: str) -> None:
        layouts = self.ensure_presets()
        if value not in {l["id"] for l in layouts}:
            raise ValueError(f"Layout “{value}” não existe. Opções: " + ", ".join(l["id"] for l in layouts))
        self.remember_key(K["selected-layouts"])
        WindowZones(self.ctx)._select(value)

    def reset_value(self) -> None:
        self.restore_key(K["selected-layouts"])
        self.forget()


@register
class ZonesActivationKey(_Tiling, Choice):
    id = "window-zones-key"
    title = "Tecla para encaixar arrastando"
    subtitle = "Segure esta tecla enquanto arrasta a janela para ver as zonas"
    icon = "input-keyboard-symbolic"
    order = 12

    def options(self) -> list[tuple[str, str]]:
        return [(str(code), name) for name, code in tl.ACTIVATION_KEYS.items()]

    def get_choice(self) -> str:
        val = list(self.gs.get_strv("tiling-system-activation-key"))
        return val[0] if val else "0"  # sem valor = Ctrl, o padrão da extensão

    def set_choice(self, value: str) -> None:
        if value not in {v for v, _ in self.options()}:
            raise ValueError("Escolha: " + ", ".join(f"{v}={n}" for v, n in self.options()))
        self.remember_key(K["tiling-system-activation-key"])
        self.gs.set_strv("tiling-system-activation-key", [value])

    def reset_value(self) -> None:
        self.restore_key(K["tiling-system-activation-key"])
        self.forget()


@register
class ZonesGaps(_Tiling, Slider):
    id = "window-zones-gaps"
    title = "Espaço entre as janelas"
    subtitle = "Arraste para deixar as janelas coladas (0) ou com uma folga entre elas"
    icon = "view-fullscreen-symbolic"
    order = 13
    minimum, maximum, step, default = 0, 24, 2, 4
    unit = "px"
    marks = (0, 4, 8, 16, 24)

    def get_value(self) -> int:
        return int(self.gs.get_uint("inner-gaps"))

    def set_value(self, value: int) -> None:
        value = max(self.minimum, min(self.maximum, int(value)))
        for name in ("inner-gaps", "outer-gaps"):
            self.remember_key(K[name])
            self.gs.set_uint(name, value)

    def reset_value(self) -> None:
        for name in ("inner-gaps", "outer-gaps"):
            self.restore_key(K[name])
        self.forget()


@register
class ZonesEditor(_Tiling, Action):
    id = "window-zones-editor"
    title = "Criar ou editar layouts"
    subtitle = "Abre o editor: divida a tela do seu jeito e salve o layout com um nome"
    icon = "document-edit-symbolic"
    order = 14
    button_label = "Abrir editor"

    def run(self) -> str:
        if not self.ctx.extensions.is_enabled(tl.UUID):
            raise RuntimeError("Ligue o “Organizador de janelas” primeiro.")
        if not has_command("gdbus"):
            raise RuntimeError("Falta o comando gdbus (pacote libglib2.0-bin).")
        bus, path, method = tl.EDITOR_BUS
        out = subprocess.run(["gdbus", "call", "--session", "--dest", bus, "--object-path", path,
                              "--method", method], capture_output=True, text=True)
        if out.returncode != 0:
            raise RuntimeError("O editor não abriu. Desligue e ligue o organizador e tente de novo.")
        return "Editor de layouts aberto"

    def create(self, name: str, spec: str) -> str:
        """Cria um layout pelo texto (usado pela linha de comando)."""
        layout = tl.parse_spec(name, spec)
        layouts = self.read_layouts()
        if any(l["id"] == layout["id"] for l in layouts):
            raise ValueError(f"Já existe um layout chamado “{layout['id']}”. Use outro nome.")
        merged, _ = tl.merge_layouts(tl.merge_layouts(layouts, tl.presets())[0], [layout])
        self.gs.set_string("layouts-json", tl.dump_layouts(merged))
        Gio.Settings.sync()
        return f"Layout “{layout['id']}” salvo com {len(layout['tiles'])} zonas"
