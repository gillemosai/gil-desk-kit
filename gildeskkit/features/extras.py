"""Funções extras simples (um clique para ligar/desligar).

Todas são feitas de chaves do GSettings; para criar mais, copie um bloco.
"""
from __future__ import annotations

from gildeskkit.core.backend import Key
from gildeskkit.core.feature import GSettingsFeature, Slider, register

IFACE = "org.gnome.desktop.interface"
WM_KEYS = "org.gnome.desktop.wm.keybindings"


# ---------------- Janelas e área de trabalho ----------------
@register
class CenterNewWindows(GSettingsFeature):
    id = "center-windows"
    title = "Abrir janelas no centro da tela"
    subtitle = "Janelas novas aparecem centralizadas"
    category = "Janelas e área de trabalho"
    icon = "zoom-fit-best-symbolic"
    order = 10

    def targets(self):
        return [(Key("org.gnome.mutter", "center-new-windows"), "true")]


@register
class AltTabWindows(GSettingsFeature):
    id = "alt-tab-windows"
    title = "Alt+Tab alterna janelas (não apps)"
    subtitle = "Cada janela aparece separada no Alt+Tab, como no Windows"
    category = "Janelas e área de trabalho"
    icon = "focus-windows-symbolic"
    order = 20

    def targets(self):
        return [
            (Key(WM_KEYS, "switch-windows"), "['<Alt>Tab']"),
            (Key(WM_KEYS, "switch-windows-backward"), "['<Shift><Alt>Tab']"),
            (Key(WM_KEYS, "switch-applications"), "@as []"),
            (Key(WM_KEYS, "switch-applications-backward"), "@as []"),
        ]


@register
class NoHotCorner(GSettingsFeature):
    id = "hot-corner-off"
    title = "Desligar o canto ativo"
    subtitle = "Encostar o mouse no canto superior esquerdo não abre mais a visão geral"
    category = "Janelas e área de trabalho"
    icon = "view-restore-symbolic"
    order = 30

    def targets(self):
        return [(Key(IFACE, "enable-hot-corners"), "false")]


@register
class ClockWeekday(GSettingsFeature):
    id = "clock-weekday"
    title = "Relógio com dia da semana"
    subtitle = "Mostra “qui 3 de dez 20:31” no painel, como no Mac"
    category = "Janelas e área de trabalho"
    icon = "preferences-system-time-symbolic"
    order = 40

    def targets(self):
        return [(Key(IFACE, "clock-show-weekday"), "true")]


@register
class BatteryPercent(GSettingsFeature):
    id = "battery-percent"
    title = "Porcentagem da bateria no painel"
    subtitle = "Mostra o número ao lado do ícone da bateria"
    category = "Janelas e área de trabalho"
    icon = "battery-good-symbolic"
    order = 50

    def targets(self):
        return [(Key(IFACE, "show-battery-percentage"), "true")]


# ---------------- Produtividade ----------------
@register
class DoNotDisturb(GSettingsFeature):
    id = "do-not-disturb"
    title = "Não perturbe"
    subtitle = "Esconde os avisos de notificação (eles continuam na central)"
    category = "Produtividade"
    icon = "notifications-disabled-symbolic"
    order = 10

    def targets(self):
        return [(Key("org.gnome.desktop.notifications", "show-banners"), "false")]


@register
class NightLight(GSettingsFeature):
    id = "night-light"
    title = "Luz noturna"
    subtitle = "Tela mais amarelada à noite para cansar menos a vista"
    category = "Produtividade"
    icon = "night-light-symbolic"
    order = 20

    def targets(self):
        return [(Key("org.gnome.settings-daemon.plugins.color", "night-light-enabled"), "true")]


@register
class ReduceAnimations(GSettingsFeature):
    id = "reduce-animations"
    title = "Desligar animações"
    subtitle = "Sistema mais ágil em máquinas lentas ou durante gravações pesadas"
    category = "Produtividade"
    icon = "power-profile-performance-symbolic"
    order = 30

    def targets(self):
        return [(Key(IFACE, "enable-animations"), "false")]


@register
class TapToClick(GSettingsFeature):
    id = "tap-to-click"
    title = "Toque para clicar no touchpad"
    subtitle = "Um toque leve no touchpad vale como clique"
    category = "Produtividade"
    icon = "input-touchpad-symbolic"
    order = 40

    def targets(self):
        return [(Key("org.gnome.desktop.peripherals.touchpad", "tap-to-click"), "true")]


# ---------------- Gravação e acessibilidade ----------------
@register
class BigCursor(GSettingsFeature):
    id = "big-cursor"
    title = "Cursor grande"
    subtitle = "Ponteiro maior, ótimo para tutoriais e gravações de tela"
    category = "Gravação e acessibilidade"
    icon = "input-mouse-symbolic"
    order = 10

    def targets(self):
        return [(Key(IFACE, "cursor-size"), str(int(self.option("size", 48))))]


@register
class CursorSize(Slider):
    id = "cursor-size"
    title = "Tamanho do cursor"
    subtitle = "Arraste a barra para aumentar ou diminuir o ponteiro do mouse"
    category = "Gravação e acessibilidade"
    icon = "input-mouse-symbolic"
    order = 11
    minimum, maximum, step, default = 16, 128, 8, 24
    unit = "px"
    marks = (24, 48, 64, 96, 128)

    KEY = Key(IFACE, "cursor-size")

    def check(self):
        if not self.b.available(self.KEY):
            return False, "Não disponível nesta versão do GNOME."
        return True, ""

    def get_value(self) -> int:
        return int(self.b.get(self.KEY) or self.default)

    def set_value(self, value: int) -> None:
        value = max(self.minimum, min(self.maximum, int(value)))
        self.remember_key(self.KEY)  # guarda o original só na primeira vez
        self.b.set(self.KEY, str(value))

    def reset_value(self) -> None:
        self.restore_key(self.KEY)
        self.forget()


@register
class LocatePointer(GSettingsFeature):
    id = "locate-pointer"
    title = "Destacar o ponteiro ao apertar Ctrl"
    subtitle = "Um círculo mostra onde está o mouse, para o público acompanhar"
    category = "Gravação e acessibilidade"
    icon = "find-location-symbolic"
    order = 20

    def targets(self):
        return [(Key(IFACE, "locate-pointer"), "true")]


@register
class LargerText(GSettingsFeature):
    id = "larger-text"
    title = "Texto maior"
    subtitle = "Aumenta as letras de todo o sistema (fica mais legível em vídeo)"
    category = "Gravação e acessibilidade"
    icon = "font-select-symbolic"
    order = 30

    def targets(self):
        return [(Key(IFACE, "text-scaling-factor"), str(float(self.option("factor", 1.15))))]
